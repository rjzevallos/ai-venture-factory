"""Project-scoped memory: one SQLite store inside each project, bound to its id.

A shared memory server lets the caller pick the project, so it cannot guarantee that a
session only reads its own project. Venture knowledge therefore lives here; there is no global
search and no fallback to another store.
"""

from datetime import datetime, timezone
import sqlite3
import stat

from .authorization import contains_secret

_LIMIT = 20


class MemoryError_(ValueError):
    pass


def _connect(project):
    path = project.path('memory', 'memory.db')
    try:
        if stat.S_ISLNK(path.lstat().st_mode):
            raise MemoryError_('memory store must not be a symlink')
    except FileNotFoundError:
        pass
    db = sqlite3.connect(path)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS observations (id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, '
               'kind TEXT NOT NULL, topic TEXT, title TEXT NOT NULL, content TEXT NOT NULL)')
    owner = db.execute("SELECT value FROM meta WHERE key='project_id'").fetchone()
    if owner is None:
        db.execute("INSERT INTO meta VALUES ('project_id', ?)", (project.id,))
        db.commit()
    elif owner[0] != project.id:
        db.close()
        raise MemoryError_('memory store belongs to another project')
    path.chmod(0o600)
    return db


def save(project, title, content, *, kind='note', topic=None):
    if contains_secret(title) or contains_secret(content):
        raise MemoryError_('refusing to store credentials')
    with _connect(project) as db:
        if topic:
            row = db.execute('SELECT id FROM observations WHERE topic=?', (topic,)).fetchone()
            if row:
                db.execute('UPDATE observations SET title=?, content=?, kind=?, created_at=? WHERE id=?',
                           (title, content, kind, _now(), row[0]))
                return row[0]
        cur = db.execute('INSERT INTO observations (created_at, kind, topic, title, content) VALUES (?, ?, ?, ?, ?)',
                         (_now(), kind, topic, title, content))
        return cur.lastrowid


def search(project, query, *, limit=10):
    terms = [t for t in str(query).split() if t][:8]
    if not terms:
        return []
    clause = ' AND '.join('(title LIKE ? ESCAPE "\\" OR content LIKE ? ESCAPE "\\")' for _ in terms)
    params = []
    for term in terms:
        like = '%' + term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_') + '%'
        params += [like, like]
    with _connect(project) as db:
        rows = db.execute(f'SELECT id, created_at, kind, topic, title FROM observations WHERE {clause} '
                          'ORDER BY id DESC LIMIT ?', (*params, min(limit, _LIMIT))).fetchall()
    return [dict(zip(('id', 'created_at', 'kind', 'topic', 'title'), r)) for r in rows]


def get(project, observation_id):
    with _connect(project) as db:
        row = db.execute('SELECT id, created_at, kind, topic, title, content FROM observations WHERE id=?',
                         (int(observation_id),)).fetchone()
    return dict(zip(('id', 'created_at', 'kind', 'topic', 'title', 'content'), row)) if row else None


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def main(argv=None):
    """CLI bound to the project that contains the cwd: save, search, get. No project selector, no global mode."""
    import argparse
    import json
    import sys
    from . import projects

    parser = argparse.ArgumentParser(prog='project_memory', description=main.__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest='command', required=True)
    q = sub.add_parser('save'); q.add_argument('title'); q.add_argument('--topic'); q.add_argument('--kind', default='note')
    q = sub.add_parser('search'); q.add_argument('query')
    q = sub.add_parser('get'); q.add_argument('id', type=int)
    opts = parser.parse_args(argv)
    try:
        project = projects.active()
        if project is None:
            raise MemoryError_('run from inside a project folder')
        if opts.command == 'save':
            out = {'id': save(project, opts.title, sys.stdin.read(16_000), kind=opts.kind, topic=opts.topic)}
        elif opts.command == 'search':
            out = search(project, opts.query)
        else:
            out = get(project, opts.id)
        print(json.dumps({'project': project.id, 'result': out}, indent=2, ensure_ascii=False))
        return 0
    except (MemoryError_, projects.ProjectError) as error:
        print(f'memory refused: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
