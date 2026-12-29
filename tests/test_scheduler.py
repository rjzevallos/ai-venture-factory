import threading
import unittest

from aifactory.scheduler import Task, run_tasks


class SchedulerTests(unittest.TestCase):
    def test_disjoint_writers_run_in_parallel_and_dependency_waits(self):
        together = threading.Barrier(2, timeout=3)
        passed = set()
        guard = threading.Lock()

        def run(task):
            if task.task_id in {"one", "two"}:
                together.wait()
                with guard:
                    passed.add(task.task_id)
                return True
            with guard:
                return passed == {"one", "two"}

        result = run_tasks([Task("join", ("one", "two")), Task("one", edit_paths=("src/a",)),
                            Task("two", edit_paths=("src/b",))], run, max_workers=2)
        self.assertEqual(result.completed, ("join", "one", "two"))
        self.assertEqual(result.failed, ())

    def test_overlapping_edit_surfaces_are_serialized(self):
        order = []
        tasks = [Task("b", edit_paths=("Src/tool.py",)), Task("a", edit_paths=("src",))]
        result = run_tasks(tasks, lambda task: order.append(task.task_id) is None, max_workers=2)
        self.assertEqual(order, ["a", "b"])
        self.assertEqual(result.completed, ("a", "b"))

    def test_failed_dependencies_block_but_old_completion_is_reused(self):
        tasks = [Task("configured"), Task("failing", ("configured",)), Task("blocked", ("failing",)), Task("independent")]
        calls = []

        def run(task):
            calls.append(task.task_id)
            return task.task_id == "independent"

        result = run_tasks(tasks, run, completed=("configured",))
        self.assertCountEqual(calls, ("failing", "independent"))
        self.assertEqual(result.completed, ("configured", "independent"))
        self.assertEqual(result.failed, ("failing",))
        self.assertEqual(result.blocked, ("blocked",))

    def test_invalid_graph_or_edit_paths_do_not_launch_tasks(self):
        for build in (lambda: [Task("a", ("b",)), Task("b", ("a",))],
                      lambda: [Task("a", ("missing",))],
                      lambda: [Task("a", edit_paths=("src/../../private",))]):
            with self.subTest(build=build), self.assertRaises(ValueError):
                run_tasks(build(), lambda task: self.fail("invalid input launched a task"))
