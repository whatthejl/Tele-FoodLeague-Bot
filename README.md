# Tele FoodLeague Bot

A private Telegram fitness game where each calendar day is a match: log food, complete activities, receive a Daily Grade, earn XP, convert XP to LP, climb the seasonal Rank ladder, and preserve a streak.

## Current Repository State

The local repository and GitHub remote were empty when this foundation was created. There were no reusable source components, migrations, tests, or deployment conventions to preserve.

## Architecture

The first vertical slice is a Python backend with a thin Telegram adapter:

- `foodleague_bot.config`: centralized game economy, class ranges, grade thresholds, ranks, and runtime settings.
- `foodleague_bot.db`: SQLite schema and repository helpers. The schema is normalized and can be moved to Postgres later without changing game services.
- `foodleague_bot.services`: deterministic business logic for builds, nutrition grading, rewards, ranks, and daily finalization.
- `foodleague_bot.telegram`: Telegram command/photo handlers. Handlers call services; they do not decide XP or LP.
- `tests`: focused tests for reward idempotency, XP to LP, streaks, season locks, and persistence rules.

AI/vision is represented by service interfaces and safe stubs in V1. Model output is structured and never directly mutates XP or LP.

## Minimum Schema

Implemented tables:

- `users`
- `player_profiles`
- `seasons`
- `season_enrollments`
- `food_logs`
- `weight_logs`
- `gym_checkins`
- `step_checkins`
- `daily_matches`
- `xp_transactions`
- `lp_transactions`
- `achievements`
- `user_achievements`
- `class_mastery`
- `rank_history`
- `admin_audit_logs`

Important constraints include one `daily_match` per user/date/season, unique ledger idempotency keys, one enrollment per user/season, unique Telegram message references where available, and indexed local-date queries for daily calculations.

## First Vertical Slice

The implemented foundation supports:

1. Telegram user creation.
2. Active season creation/lookup.
3. Class and Build enrollment with locked-season protection.
4. Manual food logging, plus photo ingestion through a structured estimate stub.
5. `/today` style nutrition totals and projected Daily Grade.
6. Idempotent Daily Match finalization.
7. XP ledger events, Lifetime XP, XP to LP conversion, streak bonus, AFK penalties.
8. Rank display from seasonal LP.

## Ambiguities To Resolve Later

- Whether V1 requires one or two food logs for a complete day. This build uses one meaningful log plus a minimum calorie proportion, both configurable, to keep the first vertical slice usable.
- Exact BMR/TDEE methodology. V1 uses Mifflin-St Jeor with stored formula version.
- Whether finalization targets the previous day automatically or allows manual same-day finalization during testing.
- AI provider choice for food photos, step screenshots, and gym validation.
- Production database target. SQLite is used now; the repository layer is intentionally narrow.

## Local Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,bot]"
Copy-Item .env.example .env
```

Set `TELEGRAM_BOT_TOKEN` and `GEMINI_API_KEY` in `.env`, then run:

```powershell
foodleague-bot
```

Run tests:

```powershell
python -m pytest
```

## Gemini AI Setup

Food and step screenshot vision uses Gemini when `GEMINI_API_KEY` is present. Without it, the bot falls back to caption parsing for development.

1. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/).
2. Copy `.env.example` to `.env`.
3. Fill:

```powershell
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-3.6-flash
```

Gemini returns structured JSON estimates. The bot stores the estimate and confidence, then deterministic application logic decides XP/LP. AI output never directly mutates the reward ledger.

## Running On This PC 24/7

Quick foreground run:

```powershell
.\scripts\run_bot.ps1
```

This script creates `.venv` if needed, installs dependencies, starts the bot, and restarts it after crashes.

Optional start-at-login Scheduled Task:

```powershell
.\scripts\install_startup_task.ps1
Start-ScheduledTask -TaskName "Tele FoodLeague Bot"
```

Uninstall the startup task:

```powershell
.\scripts\uninstall_startup_task.ps1
```

For a reliable PC host:

- Keep the PC signed in or configure the scheduled task under the account you use.
- Disable sleep: Windows Settings > System > Power > Screen and sleep.
- Keep internet stable.
- Do not commit `.env`.
- Back up `data/foodleague.sqlite3` regularly.
