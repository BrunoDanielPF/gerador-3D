"""SQLite for a single-machine invitation-only studio. No personal data in events."""

import hashlib
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

HOME = Path(__file__).resolve().parents[1] / "data" / "private"
TTL = 8 * 3600


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Store:
    def __init__(self, home=HOME):
        self.home = Path(home)
        self.home.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS accounts(id TEXT PRIMARY KEY, name TEXT UNIQUE, credential TEXT UNIQUE);
            CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, owner TEXT REFERENCES accounts, expires INTEGER);
            CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,owner TEXT REFERENCES accounts,name TEXT,created REAL);
            CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,project TEXT REFERENCES projects,name TEXT,
                created REAL,state TEXT,started REAL,finished REAL,reason TEXT,vram INTEGER);
            CREATE INDEX IF NOT EXISTS waiting ON tasks(state,created);
            """)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.home / "studio.sqlite3", timeout=8)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            with db:
                yield db
        finally:
            db.close()

    def invite(self, name):
        if not name.strip() or len(name) > 64:
            raise ValueError("Nome inválido")
        key = secrets.token_urlsafe(32)
        with self.db() as db:
            db.execute(
                "INSERT INTO accounts VALUES(?,?,?)",
                (str(uuid.uuid4()), name.strip(), digest(key)),
            )
        return key

    def login(self, key):
        with self.db() as db:
            db.execute("DELETE FROM sessions WHERE expires<=?", (time.time(),))
            who = db.execute(
                "SELECT id FROM accounts WHERE credential=?", (digest(key),)
            ).fetchone()
            if not who:
                return None
            token = secrets.token_urlsafe(32)
            db.execute(
                "INSERT INTO sessions VALUES(?,?,?)",
                (digest(token), who[0], int(time.time()) + TTL),
            )
            return token

    def user(self, token):
        with self.db() as db:
            row = db.execute(
                "SELECT owner FROM sessions WHERE token=? AND expires>?",
                (digest(token), time.time()),
            ).fetchone()
            return row[0] if row else None

    def logout(self, token):
        with self.db() as db:
            db.execute("DELETE FROM sessions WHERE token=?", (digest(token),))

    def project(self, owner, key):
        with self.db() as db:
            return db.execute(
                "SELECT * FROM projects WHERE owner=? AND id=?", (owner, key)
            ).fetchone()

    def task(self, owner, key):
        with self.db() as db:
            return db.execute(
                "SELECT t.* FROM tasks t JOIN projects p ON t.project=p.id WHERE p.owner=? AND t.id=?",
                (owner, key),
            ).fetchone()

    def history(self, owner):
        with self.db() as db:
            rows = db.execute(
                "SELECT p.id,p.name,t.id model,t.name title,t.state,t.created FROM projects p LEFT JOIN tasks t ON t.project=p.id WHERE p.owner=? ORDER BY p.created DESC,t.created DESC",
                (owner,),
            )
            return [dict(r) for r in rows]

    def reserve(self, owner, project, name, prepare):
        with self.db() as db:
            if not db.execute(
                "SELECT 1 FROM projects WHERE owner=? AND id=?", (owner, project)
            ).fetchone():
                raise KeyError
            count, total = db.execute(
                """SELECT SUM(p.owner=?),COUNT(*) FROM tasks t JOIN projects p ON p.id=t.project WHERE t.state IN ('queued','running','cancelling')""",
                (owner,),
            ).fetchone()
            if (count or 0) >= 2 or total >= 8:
                raise OverflowError
            key = str(uuid.uuid4())
            prepare(key)
            db.execute(
                "INSERT INTO tasks(id,project,name,created,state) VALUES(?,?,?,?,'queued')",
                (key, project, name, time.time()),
            )
            return key

    def next(self):
        with self.db() as db:
            row = db.execute(
                "SELECT id FROM tasks WHERE state='queued' ORDER BY created,rowid LIMIT 1"
            ).fetchone()
            if row:
                db.execute(
                    "UPDATE tasks SET state='running',started=? WHERE id=?",
                    (time.time(), row[0]),
                )
                return row[0]

    def cancel(self, owner, key):
        if not self.task(owner, key):
            raise KeyError
        with self.db() as db:
            db.execute(
                "UPDATE tasks SET state='cancelled',finished=? WHERE id=? AND state='queued'",
                (time.time(), key),
            )
            db.execute(
                "UPDATE tasks SET state='cancelling' WHERE id=? AND state='running'",
                (key,),
            )

    def finish(self, key, state, reason=None, vram=None):
        with self.db() as db:
            db.execute(
                """UPDATE tasks SET state=CASE WHEN state='cancelling' THEN 'cancelled' ELSE ? END,finished=?,reason=?,vram=? WHERE id=? AND state IN ('running','cancelling')""",
                (state, time.time(), reason, vram, key),
            )

    def recover(self):
        with self.db() as db:
            db.execute(
                """UPDATE tasks SET state=CASE WHEN state='cancelling' THEN 'cancelled' ELSE 'failed' END,finished=?,reason='restart' WHERE state IN ('running','cancelling')""",
                (time.time(),),
            )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    print(Store().invite(parser.parse_args().name))
