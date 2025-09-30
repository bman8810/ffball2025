"""
Sleeper League Adapter - Transforms Sleeper API data to internal models.

This adapter converts raw Sleeper API responses into validated Pydantic models,
handling the mapping between Sleeper's data structure and our internal schema.
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime

from src.services.sleeper_league_client import SleeperLeagueClient
from src.models.fantasy_league import League
from src.models.fantasy_team import Team, TeamRecord
from src.models.fantasy_roster import Roster, RosterSlot
from src.models.league_snapshot import LeagueSnapshot, WeeklyScore


logger = logging.getLogger(__name__)


class SleeperLeagueAdapter:
    """
    Adapter for transforming Sleeper API data to internal models.
    
    Converts Sleeper API responses into LeagueSnapshot objects with
    validated League, Team, and Roster models.
    """
    
    def __init__(self, client: Optional[SleeperLeagueClient] = None):
        """
        Initialize adapter.
        
        Args:
            client: Optional SleeperLeagueClient instance (creates one if not provided)
        """
        self.client = client or SleeperLeagueClient()
    
    def fetch_snapshot(self, league_id: str, week: int) -> LeagueSnapshot:
        """
        Fetch complete league snapshot for a specific week.
        
        Args:
            league_id: Sleeper league ID
            week: NFL week number (1-18)
        
        Returns:
            LeagueSnapshot: Complete validated snapshot
        
        Raises:
            LeagueNotFoundException: If league doesn't exist
            ValueError: If data validation fails
        """
        logger.info(f"Fetching snapshot for Sleeper league {league_id}, week {week}")
        
        # Fetch all required data from API
        league_meta = self.client.get_league_metadata(league_id)
        rosters_data = self.client.get_league_rosters(league_id)
        matchups_data = self.client.get_league_matchups(league_id, week)
        
        # Parse into models
        league = self._parse_league(league_meta)
        teams = self._parse_teams(rosters_data, matchups_data)
        rosters = self._parse_rosters(rosters_data, league_id)
        weekly_scores = self._parse_scores(matchups_data, week)
        
        # Calculate data quality score
        data_quality = self._calculate_data_quality(teams, rosters, weekly_scores)
        
        # Create snapshot
        snapshot = LeagueSnapshot(
            league_id=league_id,
            platform="sleeper",
            season=int(league_meta["season"]),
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
    
    def _parse_league(self, league_meta: Dict) -> League:
        """
        Parse Sleeper league metadata to League model.
        
        Args:
            league_meta: Raw league metadata from Sleeper API
        
        Returns:
            League: Validated league model
        """
        # Determine scoring type from settings
        scoring_settings = league_meta.get("scoring_settings", {})
        if scoring_settings.get("rec", 0) == 1.0:
            scoring_type = "ppr"
        elif scoring_settings.get("rec", 0) == 0.5:
            scoring_type = "half_ppr"
        else:
            scoring_type = "standard"
        
        return League(
            league_id=league_meta["league_id"],
            platform="sleeper",
            season=int(league_meta["season"]),
            name=league_meta["name"],
            league_type="redraft",  # Only redraft supported per spec
            status=league_meta["status"],
            team_count=league_meta["total_rosters"],
            roster_positions=league_meta["roster_positions"],
            scoring_type=scoring_type,
            settings=league_meta.get("settings", {})
        )
    
    def _parse_teams(
        self, 
        rosters_data: List[Dict],
        matchups_data: List[Dict]
    ) -> List[Team]:
        """
        Parse Sleeper rosters and matchups to Team models.
        
        Args:
            rosters_data: Raw roster data from Sleeper API
            matchups_data: Raw matchup data for calculating standings
        
        Returns:
            List[Team]: Validated team models
        """
        teams = []
        
        for roster in rosters_data:
            # Extract team record from settings
            settings = roster.get("settings", {})
            wins = settings.get("wins", 0)
            losses = settings.get("losses", 0)
            ties = settings.get("ties", 0)
            
            # Get points for/against
            points_for = float(settings.get("fpts", 0) + settings.get("fpts_decimal", 0) / 100)
            points_against = float(settings.get("fpts_against", 0) + settings.get("fpts_against_decimal", 0) / 100)
            
            # Create team model
            team = Team(
                team_id=str(roster["roster_id"]),
                league_id=str(roster.get("league_id", "")),
                platform="sleeper",
                name=roster.get("metadata", {}).get("team_name", f"Team {roster['roster_id']}"),
                owner_name=roster.get("owner_id", "Unknown"),  # Will be enhanced with user lookup if needed
                owner_id=roster.get("owner_id", ""),
                record=TeamRecord(wins=wins, losses=losses, ties=ties),
                standing=None,  # Calculated separately if needed
                points_for=points_for,
                points_against=points_against
            )
            teams.append(team)
        
        # Sort by wins (descending), then points_for for standings
        teams_sorted = sorted(
            teams,
            key=lambda t: (t.record.wins, t.points_for),
            reverse=True
        )
        
        # Assign standings
        for idx, team in enumerate(teams_sorted):
            # Find original team and update standing
            for t in teams:
                if t.team_id == team.team_id:
                    # Create new Team with standing (Pydantic models are immutable)
                    teams[teams.index(t)] = Team(
                        **t.model_dump(exclude={"standing"}),
                        standing=idx + 1
                    )
                    break
        
        return teams
    
    def _parse_rosters(
        self,
        rosters_data: List[Dict],
        league_id: str
    ) -> List[Roster]:
        """
        Parse Sleeper rosters to Roster models.
        
        Args:
            rosters_data: Raw roster data from Sleeper API
            league_id: League ID for roster association
        
        Returns:
            List[Roster]: Validated roster models
        """
        rosters = []
        
        for roster_data in rosters_data:
            slots = []
            
            # Parse starters
            starters = roster_data.get("starters", [])
            for player_id in starters:
                if player_id:  # Skip empty slots
                    slots.append(RosterSlot(
                        player_id=str(player_id),
                        designation="starter",
                        position=None  # Position lookup would require player database
                    ))
            
            # Parse bench players (all non-starters)
            all_players = roster_data.get("players", [])
            bench_players = [p for p in all_players if p not in starters]
            for player_id in bench_players:
                if player_id:
                    slots.append(RosterSlot(
                        player_id=str(player_id),
                        designation="bench",
                        position=None
                    ))
            
            # Parse reserve players (IR, taxi squad, etc.)
            reserve = roster_data.get("reserve") or []
            for player_id in reserve:
                if player_id:
                    slots.append(RosterSlot(
                        player_id=str(player_id),
                        designation="ir",
                        position=None
                    ))

            taxi = roster_data.get("taxi") or []
            for player_id in taxi:
                if player_id:
                    slots.append(RosterSlot(
                        player_id=str(player_id),
                        designation="taxi",
                        position=None
                    ))
            
            roster = Roster(
                team_id=str(roster_data["roster_id"]),
                league_id=league_id,
                platform="sleeper",
                slots=slots
            )
            rosters.append(roster)
        
        return rosters
    
    def _parse_scores(
        self,
        matchups_data: List[Dict],
        week: int
    ) -> List[WeeklyScore]:
        """
        Parse Sleeper matchups to WeeklyScore models.
        
        Args:
            matchups_data: Raw matchup data from Sleeper API
            week: Week number
        
        Returns:
            List[WeeklyScore]: Validated weekly score models
        """
        scores = []
        
        # Group matchups by matchup_id to find opponents
        matchup_groups = {}
        for matchup in matchups_data:
            matchup_id = matchup.get("matchup_id")
            if matchup_id is not None:
                if matchup_id not in matchup_groups:
                    matchup_groups[matchup_id] = []
                matchup_groups[matchup_id].append(matchup)
        
        # Create scores with opponent tracking
        for matchup_id, group in matchup_groups.items():
            for matchup in group:
                # Find opponent (other team in same matchup)
                opponent_team_id = None
                for other in group:
                    if other["roster_id"] != matchup["roster_id"]:
                        opponent_team_id = str(other["roster_id"])
                        break
                
                score = WeeklyScore(
                    team_id=str(matchup["roster_id"]),
                    week=week,
                    points=float(matchup.get("points", 0)),
                    matchup_id=matchup_id,
                    opponent_team_id=opponent_team_id
                )
                scores.append(score)
        
        # Add scores for teams with no matchup (bye week or pre-season)
        matched_team_ids = {s.team_id for s in scores}
        for matchup in matchups_data:
            team_id = str(matchup["roster_id"])
            if team_id not in matched_team_ids:
                score = WeeklyScore(
                    team_id=team_id,
                    week=week,
                    points=float(matchup.get("points", 0)),
                    matchup_id=None,
                    opponent_team_id=None
                )
                scores.append(score)
        
        return scores
    
    def _calculate_data_quality(
        self,
        teams: List[Team],
        rosters: List[Roster],
        weekly_scores: List[WeeklyScore]
    ) -> float:
        """
        Calculate data quality score (0.0-1.0).
        
        Checks:
        - All teams have rosters (1:1 mapping)
        - All teams have weekly scores
        - Rosters have reasonable player counts (>5 players)
        - Scores are non-negative
        
        Args:
            teams: Parsed teams
            rosters: Parsed rosters
            weekly_scores: Parsed scores
        
        Returns:
            float: Quality score (1.0 = perfect, 0.0 = poor)
        """
        checks_passed = 0
        total_checks = 4
        
        # Check 1: Teams-rosters 1:1 mapping
        team_ids = {t.team_id for t in teams}
        roster_team_ids = {r.team_id for r in rosters}
        if team_ids == roster_team_ids:
            checks_passed += 1
        
        # Check 2: All teams have weekly scores
        score_team_ids = {s.team_id for s in weekly_scores}
        if team_ids.issubset(score_team_ids):
            checks_passed += 1
        
        # Check 3: Rosters have reasonable player counts (>5)
        if all(len(r.all_players) > 5 for r in rosters):
            checks_passed += 1
        
        # Check 4: All scores are non-negative
        if all(s.points >= 0 for s in weekly_scores):
            checks_passed += 1
        
        return checks_passed / total_checks
