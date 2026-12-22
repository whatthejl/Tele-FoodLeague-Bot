from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path


class Database:
    def __init__(self, path: Path | str):
        self.path = Path(path)
        if self.path != Path(":memory:"):
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        schema = files("foodleague_bot.db").joinpath("schema.sql").read_text(encoding="utf-8")
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise RuntimeError("This database is newer than this bot.")
            legacy = (
                version == 0
                and connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE name='seasons'"
                ).fetchone()
            )
            if legacy:
                path = self.path.with_suffix(".pre-v11.sqlite3")
                if not path.exists():
                    with sqlite3.connect(path) as copy:
                        connection.backup(copy)
                    copy.close()
            connection.executescript("BEGIN IMMEDIATE;" + schema)
            if legacy:
                connection.execute("""INSERT INTO targets
                  SELECT e.user_id,e.season_id,date(e.created_at_utc,'+8 hours'),
                  e.calorie_target,e.protein_target,p.weight_kg,'legacy'
                  FROM season_enrollments e JOIN player_profiles p ON p.user_id=e.user_id""")
                connection.execute("""INSERT INTO progress
                  SELECT user_id,season_id,local_date,0,0,
                  CASE WHEN grade='AFK' THEN 1 ELSE 0 END,
                  sum(complete_day) OVER(PARTITION BY user_id,season_id ORDER BY local_date),
                  streak_count FROM daily_matches""")

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
