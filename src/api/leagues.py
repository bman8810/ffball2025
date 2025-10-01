"""League configuration API endpoints."""

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import List

from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException, Query

from src.models.user_config import (
    ESPNCredentials,
    SleeperCredentials,
    UserLeagueConfig,
    UserLeagueConfigCreate,
)

router = APIRouter(prefix="/api/v1", tags=["leagues"])

# Database path
DB_PATH = Path("data/recommendations.db")

# Encryption key (should be from environment variable in production)
# For now, use a fixed key (TODO: Move to .env)
ENCRYPTION_KEY = b"a3rmTs_JhF94OC3O5fNDm7CxYRYxlVSgvHwuSl1_XOY="


def _get_cipher() -> Fernet:
    """Get Fernet cipher for credential encryption."""
    return Fernet(ENCRYPTION_KEY)


def _encrypt_credentials(credentials: dict) -> str:
    """Encrypt credentials JSON to string."""
    cipher = _get_cipher()
    json_str = json.dumps(credentials)
    encrypted = cipher.encrypt(json_str.encode())
    return encrypted.decode()


def _decrypt_credentials(encrypted: str, platform: str) -> dict:
    """Decrypt credentials string to JSON."""
    cipher = _get_cipher()
    decrypted = cipher.decrypt(encrypted.encode())
    json_str = decrypted.decode()
    credentials_dict = json.loads(json_str)

    # Parse into appropriate model
    if platform == "sleeper":
        return SleeperCredentials(**credentials_dict).model_dump()
    else:  # espn
        return ESPNCredentials(**credentials_dict).model_dump()


def _fetch_league_name(platform: str, league_id: str, credentials) -> str:
    """Fetch league name from platform API using Feature 004 clients."""
    try:
        if platform == "sleeper":
            from src.services.sleeper_league_client import SleeperLeagueClient

            client = SleeperLeagueClient()
            league_meta = client.get_league_metadata(league_id)
            return league_meta.get("name", f"Sleeper League {league_id}")

        elif platform == "espn":
            from src.services.espn_league_client import ESPNLeagueClient

            if isinstance(credentials, ESPNCredentials):
                client = ESPNLeagueClient()
                # ESPN requires year - use current year
                from datetime import datetime
                year = datetime.now().year

                league = client.get_league(
                    league_id=int(league_id),
                    year=year,
                    espn_s2=credentials.espn_s2,
                    swid=credentials.swid
                )

                return league.settings.name if hasattr(league.settings, 'name') else f"ESPN League {league_id}"

    except Exception as e:
        # Fallback to generic name if API fetch fails
        return f"{platform.upper()} League {league_id}"

    return f"{platform.upper()} League {league_id}"


@router.get("/leagues")
async def list_user_leagues(
    user_id: str = Query(
        "session_default", description="User identifier (session-based)"
    ),
    active_only: bool = Query(True, description="Only return active leagues"),
) -> dict:
    """
    List user's configured fantasy leagues.

    Returns all league configurations for the user, optionally filtered by active status.
    """
    if not DB_PATH.exists():
        return {"leagues": [], "metadata": {"total_count": 0}}

    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()

        # Build query based on filters
        if active_only:
            cursor.execute(
                """
                SELECT * FROM user_league_configs
                WHERE user_id = ? AND active = TRUE
                ORDER BY created_at DESC
                """,
                (user_id,),
            )
        else:
            cursor.execute(
                """
                SELECT * FROM user_league_configs
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (user_id,),
            )

        rows = cursor.fetchall()

        # Convert rows to UserLeagueConfig objects
        columns = [desc[0] for desc in cursor.description]
        leagues = []

        for row in rows:
            config_dict = dict(zip(columns, row))

            # Decrypt credentials
            encrypted_creds = config_dict["credentials"]
            decrypted_creds = _decrypt_credentials(
                encrypted_creds, config_dict["platform"]
            )

            # Build appropriate credentials object
            if config_dict["platform"] == "sleeper":
                credentials = SleeperCredentials(**decrypted_creds)
            else:  # espn
                credentials = ESPNCredentials(**decrypted_creds)

            config_dict["credentials"] = credentials

            # Parse boolean fields
            config_dict["active"] = bool(config_dict["active"])
            config_dict["notification_enabled"] = bool(
                config_dict["notification_enabled"]
            )

            # Parse datetime fields
            config_dict["created_at"] = datetime.fromisoformat(config_dict["created_at"])
            config_dict["updated_at"] = datetime.fromisoformat(config_dict["updated_at"])

            league_config = UserLeagueConfig(**config_dict)
            leagues.append(league_config)

        return {
            "leagues": [league.model_dump() for league in leagues],
            "metadata": {"total_count": len(leagues), "active_only": active_only},
        }


@router.post("/leagues")
async def add_user_league(
    config: UserLeagueConfigCreate,
    user_id: str = Query(
        "session_default", description="User identifier (session-based)"
    ),
) -> dict:
    """
    Add a new league configuration for the user.

    Credentials are encrypted before storage using Fernet symmetric encryption.
    """
    # Generate config ID
    config_id = f"config_{uuid.uuid4().hex[:12]}"

    # Encrypt credentials
    credentials_dict = config.credentials.model_dump()
    encrypted_credentials = _encrypt_credentials(credentials_dict)

    # Fetch league name from platform using Feature 004 clients
    league_name = _fetch_league_name(config.platform, config.league_id, config.credentials)

    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()

            # Insert new configuration
            cursor.execute(
                """
                INSERT INTO user_league_configs
                (id, user_id, platform, league_id, league_name, credentials,
                 active, notification_enabled, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    config_id,
                    user_id,
                    config.platform,
                    config.league_id,
                    league_name,
                    encrypted_credentials,
                    True,
                    config.notification_enabled,
                    datetime.utcnow().isoformat(),
                    datetime.utcnow().isoformat(),
                ),
            )
            conn.commit()

        # Return created configuration
        created_config = UserLeagueConfig(
            id=config_id,
            user_id=user_id,
            platform=config.platform,
            league_id=config.league_id,
            league_name=league_name,
            credentials=config.credentials,
            active=True,
            notification_enabled=config.notification_enabled,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )

        return {
            "league": created_config.model_dump(),
            "message": f"Successfully added {config.platform} league {config.league_id}",
        }

    except sqlite3.IntegrityError as e:
        # UNIQUE constraint violation (user already has this league)
        raise HTTPException(
            status_code=409,
            detail={
                "error": "league_already_exists",
                "message": f"League {config.league_id} already configured for this user",
                "details": {"platform": config.platform, "league_id": config.league_id},
            },
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "database_error",
                "message": f"Failed to add league configuration: {str(e)}",
                "details": {"platform": config.platform},
            },
        )


@router.delete("/leagues/{config_id}")
async def remove_user_league(
    config_id: str,
    user_id: str = Query(
        "session_default", description="User identifier (session-based)"
    ),
) -> dict:
    """
    Remove a league configuration.

    Soft delete by setting active=FALSE. Historical recommendations remain.
    """
    if not DB_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail={
                "error": "config_not_found",
                "message": f"League configuration {config_id} not found",
            },
        )

    try:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()

            # Check if config exists and belongs to user
            cursor.execute(
                """
                SELECT platform, league_id FROM user_league_configs
                WHERE id = ? AND user_id = ?
                """,
                (config_id, user_id),
            )

            row = cursor.fetchone()

            if not row:
                raise HTTPException(
                    status_code=404,
                    detail={
                        "error": "config_not_found",
                        "message": f"League configuration {config_id} not found or does not belong to user",
                    },
                )

            platform, league_id = row

            # Soft delete by setting active=FALSE
            cursor.execute(
                """
                UPDATE user_league_configs
                SET active = FALSE, updated_at = ?
                WHERE id = ? AND user_id = ?
                """,
                (datetime.utcnow().isoformat(), config_id, user_id),
            )

            conn.commit()

            return {
                "message": f"Successfully removed {platform} league {league_id}",
                "config_id": config_id,
                "deleted": True,
            }

    except HTTPException:
        raise  # Re-raise HTTP exceptions
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error": "database_error",
                "message": f"Failed to remove league configuration: {str(e)}",
            },
        )
