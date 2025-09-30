"""
ESPN League Adapter - Transforms ESPN API data to internal models.

This adapter converts ESPN league data (via espn-api library) into validated
Pydantic models, including player ID mapping from ESPN to Sleeper canonical IDs.
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime

from espn_api.football import League as ESPNLeague

from src.services.espn_league_client import ESPNLeagueClient
from src.ffball2025.utils.player_id_mapper import PlayerIDMapper
from src.models.fantasy_league import League
from src.models.fantasy_team import Team, TeamRecord
from src.models.fantasy_roster import Roster, RosterSlot
from src.models.league_snapshot import LeagueSnapshot, WeeklyScore


logger = logging.getLogger(__name__)


class ESPNLeagueAdapter:
    """
    Adapter for transforming ESPN league data to internal models.

    Converts ESPN API responses (via espn-api library) into LeagueSnapshot
    objects with validated models. Maps ESPN player IDs to Sleeper canonical IDs.
    """

    def __init__(
        self,
        client: Optional[ESPNLeagueClient] = None,
        mapper: Optional[PlayerIDMapper] = None
    ):
        """
        Initialize adapter.

        Args:
            client: Optional ESPNLeagueClient instance
            mapper: Optional PlayerIDMapper instance
        """
        self.client = client or ESPNLeagueClient()
        self.mapper = mapper or PlayerIDMapper()

    def fetch_snapshot(
        self,
        league_id: int,
        year: int,
        week: int,
        espn_s2: Optional[str] = None,
        swid: Optional[str] = None
    ) -> LeagueSnapshot:
        """
        Fetch complete league snapshot for a specific week.

        Args:
            league_id: ESPN league ID (numeric)
            year: Season year
            week: NFL week number (1-18)
            espn_s2: Optional ESPN_S2 cookie override
            swid: Optional SWID cookie override

        Returns:
            LeagueSnapshot: Complete validated snapshot with mapped player IDs

        Raises:
            Exception: If authentication fails or league not accessible
        """
        logger.info(f"Fetching snapshot for ESPN league {league_id}, year {year}, week {week}")

        # Get ESPN league object
        espn_league = self.client.get_league(league_id, year, espn_s2, swid)

        # Validate league type (redraft only)
        if not self.client.is_regular_league(espn_league):
            raise ValueError(
                f"League {league_id} is not a regular/redraft league "
                "(keeper/dynasty leagues not supported)"
            )

        # Parse into models
        league = self._parse_league(espn_league)
        teams = self._parse_teams(espn_league, year)
        rosters = self._parse_rosters(espn_league, year)
        weekly_scores = self._parse_scores(espn_league, week)

        # Calculate data quality score
        data_quality = self._calculate_data_quality(teams, rosters, weekly_scores)

        # Create snapshot
        snapshot = LeagueSnapshot(
            league_id=str(league_id),
            platform="espn",
            season=year,
            week=week,
            teams=teams,
            rosters=rosters,
            weekly_scores=weekly_scores,
            data_quality_score=data_quality
        )

        logger.info(
            f"Created snapshot: {snapshot.team_count} teams, "
            f"{snapshot.total_players} players, "
            f"quality={data_quality:.2f}"
        )

        return snapshot

    def _parse_league(self, espn_league: ESPNLeague) -> League:
        """
        Parse ESPN league to League model.

        Args:
            espn_league: ESPN League object from espn-api

        Returns:
            League: Validated league model
        """
        settings = espn_league.settings

        # Determine scoring type
        # ESPN uses different scoring systems, check settings
        scoring_type = "standard"  # Default
        if hasattr(settings, 'scoring_type'):
            if 'PPR' in str(settings.scoring_type).upper():
                scoring_type = "ppr"
            elif 'HALF' in str(settings.scoring_type).upper():
                scoring_type = "half_ppr"

        # Get roster positions (ESPN doesn't expose this clearly, use default)
        roster_positions = [
            "QB", "RB", "RB", "WR", "WR", "TE", "FLEX", "D/ST", "K"
        ]

        return League(
            league_id=str(espn_league.league_id),
            platform="espn",
            season=espn_league.year,
            name=settings.name,
            league_type="redraft",  # Only redraft supported per spec
            status="active",  # ESPN doesn't have clear status field
            team_count=settings.team_count,
            roster_positions=roster_positions,
            scoring_type=scoring_type,
            settings={
                "reg_season_count": settings.reg_season_count,
                "playoff_team_count": getattr(settings, 'playoff_team_count', 0),
            }
        )

    def _parse_teams(self, espn_league: ESPNLeague, year: int) -> List[Team]:
        """
        Parse ESPN teams to Team models.

        Args:
            espn_league: ESPN League object
            year: Season year

        Returns:
            List[Team]: Validated team models
        """
        teams = []

        for espn_team in espn_league.teams:
            record = TeamRecord(
                wins=espn_team.wins,
                losses=espn_team.losses,
                ties=getattr(espn_team, 'ties', 0)
            )

            # Extract owner name from owners dict
            owners = getattr(espn_team, 'owners', {})
            if isinstance(owners, dict):
                owner_name = list(owners.values())[0] if owners else 'Unknown'
                # Use first owner key as owner_id if available, else generate from team_id
                owner_id = str(list(owners.keys())[0]) if owners else f"espn_team_{espn_team.team_id}"
            else:
                owner_name = str(owners) if owners else 'Unknown'
                owner_id = f"espn_team_{espn_team.team_id}"

            team = Team(
                team_id=str(espn_team.team_id),
                league_id=str(espn_league.league_id),
                platform="espn",
                name=espn_team.team_name,
                owner_name=owner_name,
                owner_id=owner_id,
                record=record,
                standing=espn_team.standing if hasattr(espn_team, 'standing') else None,
                points_for=float(espn_team.points_for),
                points_against=float(espn_team.points_against)
            )

            teams.append(team)

        logger.info(f"Parsed {len(teams)} teams from ESPN league")
        return teams

    def _parse_rosters(self, espn_league: ESPNLeague, year: int) -> List[Roster]:
        """
        Parse ESPN team rosters to Roster models with player ID mapping.

        Args:
            espn_league: ESPN League object
            year: Season year

        Returns:
            List[Roster]: Validated roster models with Sleeper player IDs
        """
        rosters = []
        unmapped_count = 0

        for espn_team in espn_league.teams:
            slots: List[RosterSlot] = []

            for espn_player in espn_team.roster:
                # Map ESPN player ID to Sleeper canonical ID
                espn_player_id = espn_player.playerId
                sleeper_id = self.mapper.espn_to_sleeper(espn_player_id)

                if not sleeper_id:
                    logger.warning(
                        f"Could not map ESPN player {espn_player_id} "
                        f"({espn_player.name}), skipping"
                    )
                    unmapped_count += 1
                    continue

                # Determine designation - ESPN uses lineupSlot attribute
                # lineupSlot is a LineupSlot enum value (check for BENCH, IR, etc.)
                lineup_slot = getattr(espn_player, 'lineupSlot', None)
                if lineup_slot:
                    slot_name = getattr(lineup_slot, 'name', str(lineup_slot)).upper()
                    if 'BENCH' in slot_name or slot_name == 'BE':
                        designation = 'bench'
                    elif 'IR' in slot_name or 'INJURED' in slot_name:
                        designation = 'ir'
                    else:
                        designation = 'starter'
                else:
                    # Fallback: assume starter if no lineup slot info
                    designation = 'starter'

                slot = RosterSlot(
                    player_id=sleeper_id,  # Mapped to Sleeper canonical ID
                    designation=designation,
                    position=espn_player.position
                )
                slots.append(slot)

            roster = Roster(
                team_id=str(espn_team.team_id),
                league_id=str(espn_league.league_id),
                platform="espn",
                slots=slots
            )
            rosters.append(roster)

        logger.info(
            f"Parsed {len(rosters)} rosters from ESPN league "
            f"({unmapped_count} unmapped players)"
        )

        return rosters

    def _parse_scores(self, espn_league: ESPNLeague, week: int) -> List[WeeklyScore]:
        """
        Parse ESPN box scores to WeeklyScore models.

        Args:
            espn_league: ESPN League object
            week: NFL week number

        Returns:
            List[WeeklyScore]: Weekly scores for specified week
        """
        weekly_scores = []

        try:
            box_scores = espn_league.box_scores(week=week)

            for matchup in box_scores:
                # Home team score
                home_score = WeeklyScore(
                    team_id=str(matchup.home_team.team_id),
                    week=week,
                    points=float(matchup.home_score),
                    matchup_id=None,  # ESPN doesn't have explicit matchup IDs
                    opponent_team_id=str(matchup.away_team.team_id)
                )
                weekly_scores.append(home_score)

                # Away team score
                away_score = WeeklyScore(
                    team_id=str(matchup.away_team.team_id),
                    week=week,
                    points=float(matchup.away_score),
                    matchup_id=None,
                    opponent_team_id=str(matchup.home_team.team_id)
                )
                weekly_scores.append(away_score)

            logger.info(f"Parsed {len(weekly_scores)} weekly scores for week {week}")

        except Exception as e:
            logger.warning(f"Could not fetch box scores for week {week}: {e}")

        return weekly_scores

    def _calculate_data_quality(
        self,
        teams: List[Team],
        rosters: List[Roster],
        weekly_scores: List[WeeklyScore]
    ) -> float:
        """
        Calculate data quality score based on completeness.

        Args:
            teams: Parsed teams
            rosters: Parsed rosters
            weekly_scores: Parsed weekly scores

        Returns:
            float: Data quality score (0.0-1.0)
        """
        checks = [
            len(teams) > 0,
            len(rosters) > 0,
            len(teams) == len(rosters),  # 1:1 team/roster mapping
            all(len(r.starters) > 0 for r in rosters),  # All rosters have starters
            len(weekly_scores) > 0,  # Scores available
        ]

        return sum(checks) / len(checks)