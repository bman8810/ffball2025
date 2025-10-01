/**
 * Dashboard API client functions for Feature 007.
 *
 * Provides typed API calls for roster, waiver wire, league stats, and leagues endpoints.
 */

import type {
  RosterData,
  WaiverPlayerData,
  FilterState,
  LeagueOption,
} from '../types/dashboard';
import type { LeagueStatisticsData } from '../types/league-stats';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8002';

/**
 * Handle API errors and convert to user-friendly messages.
 */
function handleAPIError(error: any): never {
  if (error.response) {
    const status = error.response.status;
    const detail = error.response.data?.detail || error.message;

    if (status === 404) {
      throw new Error(`Not found: ${detail}`);
    } else if (status === 400) {
      throw new Error(`Invalid request: ${detail}`);
    } else if (status === 500) {
      throw new Error(`Server error: ${detail}`);
    } else if (status === 429) {
      throw new Error('Rate limit exceeded. Please try again later.');
    }
  }

  throw new Error(`Network error: ${error.message || 'Unknown error'}`);
}

/**
 * Fetch user's team roster with starters, bench, and IR slots.
 */
export async function fetchRoster(
  leagueId: string,
  userTeamId: string
): Promise<RosterData> {
  try {
    const params = new URLSearchParams({
      league_id: leagueId,
      user_team_id: userTeamId,
    });

    const response = await fetch(
      `${API_BASE_URL}/api/dashboard/roster?${params}`,
      {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      }
    );

    if (!response.ok) {
      const errorData = await response.json();
      throw { response: { status: response.status, data: errorData } };
    }

    const data = await response.json();

    // Transform snake_case to camelCase
    return {
      teamId: data.team_id,
      teamName: data.team_name,
      starters: data.starters.map((slot: any) => ({
        position: slot.position,
        player: slot.player
          ? {
              playerId: slot.player.player_id,
              fullName: slot.player.full_name,
              position: slot.player.position,
              nflTeam: slot.player.nfl_team,
              fantasyPoints: slot.player.fantasy_points,
              projectedPoints: slot.player.projected_points,
              injuryStatus: slot.player.injury_status,
              stats: slot.player.stats,
            }
          : null,
        isLocked: slot.is_locked,
      })),
      bench: data.bench.map((slot: any) => ({
        position: slot.position,
        player: slot.player
          ? {
              playerId: slot.player.player_id,
              fullName: slot.player.full_name,
              position: slot.player.position,
              nflTeam: slot.player.nfl_team,
              fantasyPoints: slot.player.fantasy_points,
              projectedPoints: slot.player.projected_points,
              injuryStatus: slot.player.injury_status,
              stats: slot.player.stats,
            }
          : null,
        isLocked: slot.is_locked,
      })),
      ir:
        data.ir === null
          ? null
          : data.ir.map((slot: any) => ({
              position: slot.position,
              player: slot.player
                ? {
                    playerId: slot.player.player_id,
                    fullName: slot.player.full_name,
                    position: slot.player.position,
                    nflTeam: slot.player.nfl_team,
                    fantasyPoints: slot.player.fantasy_points,
                    projectedPoints: slot.player.projected_points,
                    injuryStatus: slot.player.injury_status,
                    stats: slot.player.stats,
                  }
                : null,
              isLocked: slot.is_locked,
            })),
      totalPoints: data.total_points,
      weeklyRank: data.weekly_rank,
    };
  } catch (error) {
    return handleAPIError(error);
  }
}

/**
 * Fetch available waiver wire players with filtering and sorting.
 */
export async function fetchWaiverWire(
  leagueId: string,
  filters: Partial<FilterState>
): Promise<{ players: WaiverPlayerData[]; totalCount: number; hasMore: boolean }> {
  try {
    const params = new URLSearchParams({ league_id: leagueId });

    if (filters.positionFilter && filters.positionFilter.length > 0) {
      params.append('position_filter', filters.positionFilter.join(','));
    }
    if (filters.teamFilter && filters.teamFilter.length > 0) {
      params.append('team_filter', filters.teamFilter.join(','));
    }
    if (filters.searchQuery) {
      params.append('search', filters.searchQuery);
    }
    if (filters.sortColumn) {
      params.append('sort_by', filters.sortColumn);
    }
    if (filters.sortDirection) {
      params.append('sort_dir', filters.sortDirection);
    }
    if (filters.pageSize !== undefined) {
      params.append('limit', filters.pageSize.toString());
    }
    if (filters.currentPage !== undefined && filters.pageSize !== undefined) {
      const offset = (filters.currentPage - 1) * filters.pageSize;
      params.append('offset', offset.toString());
    }

    const response = await fetch(
      `${API_BASE_URL}/api/dashboard/waiver-wire?${params}`,
      {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      }
    );

    if (!response.ok) {
      const errorData = await response.json();
      throw { response: { status: response.status, data: errorData } };
    }

    const data = await response.json();

    return {
      players: data.players.map((player: any) => ({
        playerId: player.player_id,
        fullName: player.full_name,
        position: player.position,
        nflTeam: player.nfl_team,
        fantasyPoints: player.fantasy_points,
        projectedPoints: player.projected_points,
        injuryStatus: player.injury_status,
        availabilityStatus: player.availability_status,
        waiverPriority: player.waiver_priority,
        percentOwned: player.percent_owned,
        trendingDirection: player.trending_direction,
        recommendationScore: player.recommendation_score,
        stats: player.stats,
      })),
      totalCount: data.total_count,
      hasMore: data.has_more,
    };
  } catch (error) {
    return handleAPIError(error);
  }
}

/**
 * Fetch comprehensive league statistics.
 */
export async function fetchLeagueStats(
  leagueId: string
): Promise<LeagueStatisticsData> {
  try {
    const params = new URLSearchParams({ league_id: leagueId });

    const response = await fetch(
      `${API_BASE_URL}/api/dashboard/league-stats?${params}`,
      {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
      }
    );

    if (!response.ok) {
      const errorData = await response.json();
      throw { response: { status: response.status, data: errorData } };
    }

    const data = await response.json();

    // Transform snake_case to camelCase
    return {
      leagueId: data.league_id,
      leagueName: data.league_name,
      currentWeek: data.current_week,
      standings: data.standings.map((standing: any) => ({
        teamId: standing.team_id,
        teamName: standing.team_name,
        wins: standing.wins,
        losses: standing.losses,
        ties: standing.ties,
        pointsFor: standing.points_for,
        pointsAgainst: standing.points_against,
        rank: standing.rank,
      })),
      weeklyLeaders: {
        topScoringTeam: {
          teamId: data.weekly_leaders.top_scoring_team.team_id,
          teamName: data.weekly_leaders.top_scoring_team.team_name,
          points: data.weekly_leaders.top_scoring_team.points,
        },
        topScoringPlayer: {
          playerId: data.weekly_leaders.top_scoring_player.player_id,
          playerName: data.weekly_leaders.top_scoring_player.player_name,
          position: data.weekly_leaders.top_scoring_player.position,
          points: data.weekly_leaders.top_scoring_player.points,
        },
        mostTransactions: {
          teamId: data.weekly_leaders.most_transactions.team_id,
          teamName: data.weekly_leaders.most_transactions.team_name,
          transactionCount: data.weekly_leaders.most_transactions.transaction_count,
        },
      },
      seasonLeaders: {
        highestTotalPoints: {
          teamId: data.season_leaders.highest_total_points.team_id,
          teamName: data.season_leaders.highest_total_points.team_name,
          wins: data.season_leaders.highest_total_points.wins,
          losses: data.season_leaders.highest_total_points.losses,
          ties: data.season_leaders.highest_total_points.ties,
          pointsFor: data.season_leaders.highest_total_points.points_for,
          pointsAgainst: data.season_leaders.highest_total_points.points_against,
          rank: data.season_leaders.highest_total_points.rank,
        },
        mostWins: {
          teamId: data.season_leaders.most_wins.team_id,
          teamName: data.season_leaders.most_wins.team_name,
          wins: data.season_leaders.most_wins.wins,
          losses: data.season_leaders.most_wins.losses,
          ties: data.season_leaders.most_wins.ties,
          pointsFor: data.season_leaders.most_wins.points_for,
          pointsAgainst: data.season_leaders.most_wins.points_against,
          rank: data.season_leaders.most_wins.rank,
        },
        mostTransactions: {
          teamId: data.season_leaders.most_transactions.team_id,
          teamName: data.season_leaders.most_transactions.team_name,
          totalTransactions: data.season_leaders.most_transactions.total_transactions,
        },
      },
      playoffPicture: {
        playoffTeams: data.playoff_picture.playoff_teams,
        playoffCutoff: data.playoff_picture.playoff_cutoff,
        clinched: data.playoff_picture.clinched,
        eliminated: data.playoff_picture.eliminated,
      },
      headToHead: data.head_to_head.map((h2h: any) => ({
        team1Id: h2h.team1_id,
        team1Name: h2h.team1_name,
        team2Id: h2h.team2_id,
        team2Name: h2h.team2_name,
        team1Wins: h2h.team1_wins,
        team2Wins: h2h.team2_wins,
        ties: h2h.ties,
      })),
    };
  } catch (error) {
    return handleAPIError(error);
  }
}

/**
 * Fetch user's configured leagues.
 */
export async function fetchLeagues(userId?: string): Promise<LeagueOption[]> {
  try {
    const params = new URLSearchParams();
    if (userId) {
      params.append('user_id', userId);
    }

    const url =
      params.toString().length > 0
        ? `${API_BASE_URL}/api/dashboard/leagues?${params}`
        : `${API_BASE_URL}/api/dashboard/leagues`;

    const response = await fetch(url, {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw { response: { status: response.status, data: errorData } };
    }

    const data = await response.json();

    return data.leagues.map((league: any) => ({
      leagueId: league.league_id,
      leagueName: league.league_name,
      platform: league.platform,
      userTeamId: league.user_team_id,
      isActive: league.is_active,
    }));
  } catch (error) {
    return handleAPIError(error);
  }
}
