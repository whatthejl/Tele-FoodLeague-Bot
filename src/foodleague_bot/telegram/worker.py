import asyncio
import logging
import sqlite3
from contextlib import suppress
from datetime import timedelta

from telegram.error import TelegramError

from foodleague_bot.timeutils import utc_now


def backup(database, day):
    directory = database.path.parent / "backups"
    directory.mkdir(exist_ok=True)
    path = directory / f"{database.path.name}.{day}.sqlite3"
    if path.exists():
        return
    temporary = path.with_suffix(".tmp")
    with database.connect() as db, sqlite3.connect(temporary) as destination:
        db.backup(destination)
    destination.close()
    db.close()
    temporary.replace(path)
    for old in sorted(directory.glob(database.path.name + ".????-??-??.sqlite3"))[:-14]:
        old.unlink()


class Worker:
    def __init__(self, controller):
        self.controller = controller
        self.service = controller.service

    async def start(self, app):
        self.task = asyncio.create_task(self.run(app.bot))

    async def stop(self, app):
        self.task.cancel()
        with suppress(asyncio.CancelledError):
            await self.task

    async def run(self, bot):
        while True:
            try:
                now = utc_now()
                d = now.astimezone(self.service.community_timezone).date()
                self.service.settle(now)
                await asyncio.to_thread(backup, self.service.database, d)
                await self.deliver(bot)
            except Exception:
                logging.getLogger(__name__).exception("Scheduled work failed. Retrying.")
            local = utc_now().astimezone(self.service.community_timezone)
            midnight = (local + timedelta(days=1)).replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            await asyncio.sleep(min(30, (midnight - local).total_seconds()))

    async def deliver(self, bot):
        with self.service.database.transaction() as db:
            rows = db.execute(
                "SELECT * FROM notices WHERE sent=0 AND attempts<5 ORDER BY id LIMIT 25"
            ).fetchall()
        for row in rows:
            sent = 0
            try:
                if self.controller.allowed(row["recipient"]):
                    await bot.send_message(row["recipient"], row["body"])
                sent = 1
            except TelegramError as exc:
                logging.getLogger(__name__).warning(
                    "Notice %s failed (%s)", row["id"], type(exc).__name__
                )
            with self.service.database.transaction() as db:
                db.execute(
                    "UPDATE notices SET sent=?,attempts=attempts+1 WHERE id=?", (sent, row["id"])
                )
