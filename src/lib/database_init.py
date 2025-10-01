"""Database initialization and schema management."""

import sqlite3
from pathlib import Path


DB_PATH = Path("data/recommendations.db")


def init_database() -> None:
    """Initialize SQLite database with all required tables."""
    # Ensure data directory exists
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        # User league configurations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_league_configs (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                league_id TEXT NOT NULL,
                league_name TEXT,
                credentials TEXT NOT NULL,
                active BOOLEAN DEFAULT TRUE,
                notification_enabled BOOLEAN DEFAULT FALSE,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, platform, league_id)
            )
        """)

        # Waiver recommendations cache table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS waiver_recommendations (
                id TEXT PRIMARY KEY,
                league_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                player_id TEXT NOT NULL,
                player_name TEXT NOT NULL,
                position TEXT NOT NULL,
                nfl_team TEXT NOT NULL,
                recommendation_score REAL NOT NULL,
                projected_points_4wk REAL,
                positional_need_score REAL,
                schedule_strength_score REAL,
                injury_risk_score REAL,
                recent_trend_score REAL,
                rationale TEXT,
                available_on_waiver BOOLEAN DEFAULT TRUE,
                created_at TEXT NOT NULL,
                UNIQUE(league_id, user_id, player_id, created_at)
            )
        """)

        # Trade recommendations cache table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trade_recommendations (
                id TEXT PRIMARY KEY,
                league_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                platform TEXT NOT NULL,
                user_team_id TEXT NOT NULL,
                partner_team_id TEXT NOT NULL,
                partner_team_name TEXT,
                players_out TEXT NOT NULL,
                players_in TEXT NOT NULL,
                fairness_score REAL NOT NULL,
                user_value_gain REAL NOT NULL,
                partner_value_gain REAL NOT NULL,
                positional_fit_score REAL,
                schedule_optimization_score REAL,
                user_benefit TEXT,
                partner_benefit TEXT,
                trade_type TEXT,
                created_at TEXT NOT NULL,
                UNIQUE(league_id, user_id, user_team_id, partner_team_id, created_at)
            )
        """)

        # User scoring configurations table (NEW)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_scoring_configs (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                league_id TEXT,
                opportunity_weight_pct REAL NOT NULL DEFAULT 35.0,
                efficiency_weight_pct REAL NOT NULL DEFAULT 25.0,
                schedule_weight_pct REAL NOT NULL DEFAULT 15.0,
                trend_weight_pct REAL NOT NULL DEFAULT 15.0,
                positional_need_weight_pct REAL NOT NULL DEFAULT 10.0,
                is_custom BOOLEAN DEFAULT FALSE,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(user_id, league_id)
            )
        """)

        conn.commit()


if __name__ == "__main__":
    init_database()
    print(f"✅ Database initialized at {DB_PATH}")
