PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    telegram_user_id INTEGER NOT NULL UNIQUE,
    username TEXT,
    display_name TEXT,
    timezone TEXT NOT NULL DEFAULT 'Asia/Singapore',
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS player_profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    age INTEGER,
    sex TEXT,
    height_cm REAL,
    weight_kg REAL,
    activity_level TEXT,
    lifetime_xp INTEGER NOT NULL DEFAULT 0,
    best_streak INTEGER NOT NULL DEFAULT 0,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS seasons (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    starts_at_utc TEXT NOT NULL,
    ends_at_utc TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 0,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_seasons_active_dates
ON seasons(active, starts_at_utc, ends_at_utc);

CREATE TABLE IF NOT EXISTS season_enrollments (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    class_name TEXT NOT NULL,
    calorie_modifier REAL NOT NULL,
    bmr REAL NOT NULL,
    maintenance_calories REAL NOT NULL,
    calorie_target INTEGER NOT NULL,
    protein_target INTEGER NOT NULL,
    build_formula_version TEXT NOT NULL,
    protein_formula_version TEXT NOT NULL,
    locked_at_utc TEXT,
    season_lp INTEGER NOT NULL DEFAULT 0,
    current_streak INTEGER NOT NULL DEFAULT 0,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE(user_id, season_id)
);

CREATE INDEX IF NOT EXISTS idx_enrollments_user_season
ON season_enrollments(user_id, season_id);

CREATE TABLE IF NOT EXISTS food_logs (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    logged_at_utc TEXT NOT NULL,
    local_date TEXT NOT NULL,
    telegram_message_id INTEGER,
    image_file_id TEXT,
    detected_foods_json TEXT NOT NULL DEFAULT '[]',
    calories INTEGER NOT NULL,
    protein_g REAL NOT NULL,
    carbs_g REAL NOT NULL DEFAULT 0,
    fat_g REAL NOT NULL DEFAULT 0,
    confidence TEXT NOT NULL DEFAULT 'manual',
    confirmed INTEGER NOT NULL DEFAULT 1,
    edited INTEGER NOT NULL DEFAULT 0,
    deleted INTEGER NOT NULL DEFAULT 0,
    audit_json TEXT NOT NULL DEFAULT '[]',
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE(user_id, telegram_message_id)
);

CREATE INDEX IF NOT EXISTS idx_food_logs_user_date
ON food_logs(user_id, season_id, local_date, deleted);

CREATE TABLE IF NOT EXISTS weight_logs (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    logged_at_utc TEXT NOT NULL,
    local_date TEXT NOT NULL,
    telegram_message_id INTEGER,
    weight_kg REAL NOT NULL,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE(user_id, season_id, local_date)
);

CREATE TABLE IF NOT EXISTS gym_checkins (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    checked_in_at_utc TEXT NOT NULL,
    local_date TEXT NOT NULL,
    telegram_message_id INTEGER,
    media_file_id TEXT,
    verification_result TEXT NOT NULL,
    confidence TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    UNIQUE(user_id, telegram_message_id)
);

CREATE TABLE IF NOT EXISTS step_checkins (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    checked_in_at_utc TEXT NOT NULL,
    local_date TEXT NOT NULL,
    telegram_message_id INTEGER,
    screenshot_file_id TEXT,
    detected_steps INTEGER NOT NULL,
    screenshot_date TEXT,
    awarded_tier_xp INTEGER NOT NULL,
    confidence TEXT NOT NULL,
    verification_result TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    UNIQUE(user_id, telegram_message_id)
);

CREATE TABLE IF NOT EXISTS daily_matches (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    local_date TEXT NOT NULL,
    grade TEXT NOT NULL,
    complete_day INTEGER NOT NULL,
    calories INTEGER NOT NULL,
    protein_g REAL NOT NULL,
    adherence_score REAL NOT NULL,
    daily_xp INTEGER NOT NULL,
    base_lp INTEGER NOT NULL,
    streak_bonus_lp INTEGER NOT NULL,
    afk_penalty_lp INTEGER NOT NULL,
    total_lp INTEGER NOT NULL,
    streak_count INTEGER NOT NULL,
    finalized_at_utc TEXT NOT NULL,
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL,
    UNIQUE(user_id, season_id, local_date)
);

CREATE INDEX IF NOT EXISTS idx_daily_matches_user_date
ON daily_matches(user_id, season_id, local_date);

CREATE TABLE IF NOT EXISTS xp_transactions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    local_date TEXT NOT NULL,
    event_type TEXT NOT NULL,
    xp_amount INTEGER NOT NULL CHECK (xp_amount >= 0),
    related_table TEXT,
    related_id INTEGER,
    idempotency_key TEXT NOT NULL UNIQUE,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_xp_transactions_user_date
ON xp_transactions(user_id, season_id, local_date);

CREATE TABLE IF NOT EXISTS lifetime_xp_applied (
    xp_transaction_id INTEGER PRIMARY KEY REFERENCES xp_transactions(id) ON DELETE CASCADE,
    applied_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lp_transactions (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    local_date TEXT NOT NULL,
    event_type TEXT NOT NULL,
    lp_amount INTEGER NOT NULL,
    related_table TEXT,
    related_id INTEGER,
    idempotency_key TEXT NOT NULL UNIQUE,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at_utc TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_lp_transactions_user_date
ON lp_transactions(user_id, season_id, local_date);

CREATE TABLE IF NOT EXISTS achievements (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    config_json TEXT NOT NULL DEFAULT '{}',
    active INTEGER NOT NULL DEFAULT 1,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS user_achievements (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    achievement_id INTEGER NOT NULL REFERENCES achievements(id) ON DELETE CASCADE,
    season_id INTEGER REFERENCES seasons(id) ON DELETE SET NULL,
    earned_at_utc TEXT NOT NULL,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE(user_id, achievement_id)
);

CREATE TABLE IF NOT EXISTS class_mastery (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    class_name TEXT NOT NULL,
    seasons_completed INTEGER NOT NULL DEFAULT 0,
    completed_days INTEGER NOT NULL DEFAULT 0,
    s_grades INTEGER NOT NULL DEFAULT 0,
    mastery_level INTEGER NOT NULL DEFAULT 0,
    updated_at_utc TEXT NOT NULL,
    UNIQUE(user_id, class_name)
);

CREATE TABLE IF NOT EXISTS rank_history (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    season_id INTEGER NOT NULL REFERENCES seasons(id) ON DELETE CASCADE,
    local_date TEXT NOT NULL,
    rank_name TEXT NOT NULL,
    division_lp INTEGER NOT NULL,
    total_lp INTEGER NOT NULL,
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS admin_audit_logs (
    id INTEGER PRIMARY KEY,
    admin_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    target_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    season_id INTEGER REFERENCES seasons(id) ON DELETE SET NULL,
    action TEXT NOT NULL,
    reason TEXT NOT NULL,
    before_json TEXT NOT NULL DEFAULT '{}',
    after_json TEXT NOT NULL DEFAULT '{}',
    created_at_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rules (
 season_id INTEGER PRIMARY KEY REFERENCES seasons(id), version TEXT NOT NULL, settings TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS progress (
 user_id INTEGER REFERENCES users(id), season_id INTEGER REFERENCES seasons(id),
 local_date TEXT, shields INTEGER, spent INTEGER, afk INTEGER, completed INTEGER,
 lifetime_streak INTEGER, PRIMARY KEY(user_id,season_id,local_date)
);
CREATE TABLE IF NOT EXISTS targets (
 user_id INTEGER REFERENCES users(id), season_id INTEGER REFERENCES seasons(id),
 effective TEXT, calories INTEGER, protein INTEGER, weight REAL, source TEXT,
 PRIMARY KEY(user_id, season_id, effective)
);
CREATE TABLE IF NOT EXISTS pauses (
 id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id),
 start TEXT, finish TEXT, status TEXT DEFAULT 'pending'
);
CREATE TABLE IF NOT EXISTS archives (
 season_id INTEGER PRIMARY KEY REFERENCES seasons(id), results TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS notices (
 id INTEGER PRIMARY KEY, recipient INTEGER, body TEXT, sent INTEGER DEFAULT 0,
 attempts INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS measurements (
 user_id INTEGER REFERENCES users(id), local_date TEXT, body_fat REAL, muscle_kg REAL,
 PRIMARY KEY(user_id, local_date)
);
PRAGMA user_version=1;

CREATE TABLE IF NOT EXISTS next_builds (
 user_id INTEGER PRIMARY KEY REFERENCES users(id),
 season_id INTEGER REFERENCES seasons(id), build TEXT NOT NULL
);
