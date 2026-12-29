"""Schedule trusted task callbacks in dependency order with disjoint edit surfaces."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable, Iterable

from .authorization import path_parts
from .core import RUN_ID


@dataclass(frozen=True, slots=True)
class Task:
    task_id: str
    dependencies: tuple[str, ...] = ()
    edit_paths: tuple[str, ...] = ()

    def __post_init__(self):
        if not isinstance(self.task_id, str) or not RUN_ID.fullmatch(self.task_id):
            raise ValueError("invalid task ID")
        if (not isinstance(self.dependencies, tuple) or not isinstance(self.edit_paths, tuple)
                or any(not isinstance(dep, str) or not RUN_ID.fullmatch(dep) for dep in self.dependencies)
                or len(set(self.dependencies)) != len(self.dependencies)):
            raise ValueError("invalid task dependencies or edit paths")
        for path in self.edit_paths:
            path_parts(path)


@dataclass(frozen=True, slots=True)
class ScheduleResult:
    completed: tuple[str, ...]
    failed: tuple[str, ...]
    blocked: tuple[str, ...]


def _graph(tasks: Iterable[Task]) -> dict[str, Task]:
    graph = {}
    for task in tasks:
        if not isinstance(task, Task) or task.task_id in graph:
            raise ValueError("invalid or duplicate task")
        graph[task.task_id] = task
    remaining = {name: set(task.dependencies) for name, task in graph.items()}
    if any(not names <= graph.keys() for names in remaining.values()):
        raise ValueError("unknown dependency")
    while remaining:
        roots = {name for name, names in remaining.items() if not names}
        if not roots:
            raise ValueError("cyclic task graph")
        remaining = {name: names - roots for name, names in remaining.items() if name not in roots}
    return graph


def _overlaps(a: tuple[str, ...], b: tuple[str, ...]) -> bool:
    size = min(len(a), len(b))
    return a[:size] == b[:size]


def run_tasks(tasks: Iterable[Task], runner: Callable[[Task], bool], *, completed: Iterable[str] = (),
              max_workers: int = 4) -> ScheduleResult:
    """Only a trusted callback may perform work; this scheduler is not a filesystem sandbox.

    The caller must enforce the granted paths, reject aliases and require OS-level
    isolation for untrusted writers. All declared writes to the same path or tree
    are serialized conservatively, including case variants.
    """
    if type(max_workers) is not int or not 1 <= max_workers <= 16:
        raise ValueError("invalid worker limit")
    graph = _graph(tasks)
    done = set(completed)
    if not done <= graph.keys() or any(not set(graph[name].dependencies) <= done for name in done):
        raise ValueError("invalid completed tasks for dependency graph")
    edits = {name: tuple(path_parts(surface.casefold()) for surface in task.edit_paths)
             for name, task in graph.items()}
    pending = set(graph) - done
    failed: set[str] = set()
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        while pending:
            batch: list[str] = []
            reserved: list[tuple[str, ...]] = []
            for name in sorted(pending):
                if len(batch) == max_workers:
                    break
                if set(graph[name].dependencies) <= done and not any(
                    _overlaps(path, prior) for path in edits[name] for prior in reserved
                ):
                    batch.append(name)
                    reserved.extend(edits[name])
            if not batch:
                break  # Only tasks depending on failed or blocked tasks remain.
            futures = {name: pool.submit(runner, graph[name]) for name in batch}
            for name, future in futures.items():
                try:
                    accepted = future.result() is True
                except Exception:
                    accepted = False
                (done if accepted else failed).add(name)
            pending.difference_update(batch)
    return ScheduleResult(tuple(sorted(done)), tuple(sorted(failed)), tuple(sorted(pending)))
