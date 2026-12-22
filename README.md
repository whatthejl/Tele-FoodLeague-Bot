# Tele FoodLeague Bot

A private Telegram fitness league with daily matches and three-month seasons. Read the [game manual](docs/GAME_MANUAL.md) and [quick start](docs/QUICK_START.md).

## Run one bot instance

Use Python 3.11+ and a persistent local disk. On Windows, from the repository root in PowerShell, run the following commands.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Set `TELEGRAM_BOT_TOKEN` in the local .env file. Keep the file private. Set `ADMIN_TELEGRAM_IDS` and `PLAYER_TELEGRAM_IDS` to comma-separated numeric Telegram user IDs before inviting anyone. Admins also have player access. **Leaving both lists empty accepts all private chats.** Group chats are ignored. Keep `COMMUNITY_TIMEZONE=Asia/Singapore` for the official rules.

Run `foodleague-bot` or use `.\scripts\run_bot.ps1` for the Windows restart loop. To launch at login use `.\scripts\install_startup_task.ps1`. Remove with `.\scripts\uninstall_startup_task.ps1`. Keep the machine awake and online. Use one polling process per token and database.

Leave `GEMINI_API_KEY` empty to play without an external AI provider. Manual meals, numeric photo captions, gym media and dated manual step screenshots work without it. If configured, the existing vision provider can receive meal images and step screenshots for estimation. Inform players before enabling it. Keep gym photos marked with the gym caption.

## Player commands

| Action | How |
|---|---|
| Join | /start then /build. Follow the prompts, review calories and protein, optionally enter a different protein target, and confirm. /cancel exits a prompt. |
| Next season | /nextbuild saves or replaces a build for automatic enrollment at the next boundary. Otherwise rejoin with /build. |
| Meals | /food 850 48 95 28 for kcal, protein, carbs and fat in grams. The last two are optional. For a photo use the same numbers as a caption, edit by typing replacement numbers, and confirm. |
| Corrections | /meals lists today's IDs. /edit 12 500 35 40 20 or /delete 12 updates meal 12. Removing the last meal reverses its food XP. |
| Gym | Send a photo captioned gym, a round video, or use /gym followed by a photo. |
| Steps | Attach the screenshot with caption `steps YYYY-MM-DD 10500` using today's date and your actual count. Only the highest tier pays. Evidence is self-reported. |
| Measurements | /weight 75.3 records or corrects today's kg. /composition 18 32 records optional body fat percent and muscle kg. /trends shows rolling means and changes. |
| Review | /recalibrate once per calendar month after enrollment month. Uses mean weight from at least three readings within 14 days. Keeps modifier and protein unchanged. |
| Scores | /today /profile /rank /history /achievements /season /leaderboard /weekly |
| Records | /honours for the last season or /honours 1 for a season ID. /podiums lists completed weeks or accepts a season ID. |
| Pause | /pause YYYY-MM-DD YYYY-MM-DD requests an inclusive date range. Keep playing until approved. |

## League operations

The first season starts on the local date of first registration or league lookup. The scheduler closes all enrolled players' days at midnight, catches up in chronological order after downtime and archives final and peak ranks, class history, weekly podiums and honours. Dates are half-open internally. Missing days before enrollment do not count. Only the latest missed daily result is queued on catch-up. The notification queue retries failed deliveries up to five times. A restart during delivery can repeat a message. Match rewards remain idempotent.

The 1.1 rules snapshot includes grade weights, XP, streak tiers, penalties and normalized apex thresholds. Grades use linear interpolation and an S component minimum. Any positive-calorie confirmed entry qualifies. First Blood is a permanent unlock. Streak achievements use lifetime streaks. Most Improved uses the difference in final LP for players in both consecutive seasons. Weekly rankings are within a season and use earned LP after the zero floor.

Admins use /admin to see players and requests. Actions require a reason. /audit shows the latest 20 actions.

- /approve 3 travel or /deny 3 expired handles pause request 3. Approval starts no earlier than today. If already logged, request tomorrow instead.
- /target 123456 2100 140 approved adjustment schedules calorie and protein targets for the next day in this season.
- /correct 123456 12 500 35 40 20 portion typo corrects an existing settled meal in the current season. Use the Telegram user ID and the meal ID from /history. The transaction rebuilds affected matches and rank history using dated targets. Archived seasons stay closed.

## Storage and recovery

SQLite defaults to `data/foodleague.sqlite3`. Treat the database and backups as sensitive. They include measurements, Telegram identifiers, file references and admin records. Restrict host access. The worker retains 14 daily local SQLite snapshots under the database's backups directory. Maintain an independent off-host copy. Stop the bot before restoring a snapshot, preserve the current database separately, copy the chosen snapshot to the configured path, and restart. Check logs and /history after recovery.

On first upgrade from the original schema a separate .pre-v11.sqlite3 snapshot is saved. Migration preserves previously finalized scores and existing season dates, including any original year-long season. It seeds progress from those records without retroactive shields. New seasons use three calendar months. Check a copy before upgrading an existing league. For a fresh competition choose a new DATABASE_URL and retain the original file.

## Verification

Run `python -m pytest -q` and `python -m ruff check src tests`. Tests use temporary SQLite databases and simulated Telegram interactions. For a live smoke test, use a separate token and database, enroll two test accounts, log a meal and gym photo, check /today, then verify /history and /leaderboard after midnight. Confirm the backup can be opened and restarted independently before the official season.
