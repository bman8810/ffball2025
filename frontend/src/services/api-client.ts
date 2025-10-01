/**
 * API Client for Fantasy Football Recommendations Backend
 *
 * Provides typed functions for interacting with backend REST API.
 * Uses ky library for HTTP requests with automatic retry logic.
 */

import ky from 'ky';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8002';

const api = ky.create({
  prefixUrl: API_BASE,
  retry: {
    limit: 3,
    methods: ['get', 'post', 'delete'],
    statusCodes: [408, 413, 429, 500, 502, 503, 504],
  },
  timeout: 30000, // 30 seconds
});

// ============================================================================
// Types
// ============================================================================

export interface WaiverRecommendation {
  id: string;
  league_id: string;
  user_id: string;
  platform: 'sleeper' | 'espn';
  player_id: string;
  player_name: string;
  position: string;
  nfl_team: string;
  recommendation_score: number;
  projected_points_4wk: number;
  positional_need_score: number;
  schedule_strength_score: number;
  injury_risk_score: number;
  recent_trend_score: number;
  rationale: string;
  available_on_waiver: boolean;
  created_at: string;
}

export interface TradePlayer {
  player_id: string;
  player_name: string;
  position: string;
  projected_points_ros: number;
}

export interface TradeRecommendation {
  id: string;
  league_id: string;
  user_id: string;
  platform: 'sleeper' | 'espn';
  user_team_id: string;
  partner_team_id: string;
  partner_team_name: string;
  players_out: TradePlayer[];
  players_in: TradePlayer[];
  fairness_score: number;
  user_value_gain: number;
  partner_value_gain: number;
  positional_fit_score: number;
  schedule_optimization_score: number;
  user_benefit: string;
  partner_benefit: string;
  trade_type: 'win_now' | 'sell_high' | 'buy_low' | 'balanced';
  created_at: string;
}

export interface LeagueConfig {
  id: string;
  user_id: string;
  platform: 'sleeper' | 'espn';
  league_id: string;
  league_name: string | null;
  active: boolean;
  notification_enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface SleeperCredentials {
  user_id: string;
}

export interface ESPNCredentials {
  swid: string;
  espn_s2: string;
}

export interface LeagueConfigCreate {
  platform: 'sleeper' | 'espn';
  league_id: string;
  credentials: SleeperCredentials | ESPNCredentials;
  notification_enabled?: boolean;
}

// ============================================================================
// API Functions
// ============================================================================

/**
 * Get waiver wire player recommendations for a league.
 */
export async function getWaiverRecommendations(params: {
  leagueId: string;
  platform: 'sleeper' | 'espn';
  userTeamId: string;
  positionFilter?: string[];
  maxResults?: number;
  forceRefresh?: boolean;
}): Promise<{
  recommendations: WaiverRecommendation[];
  metadata: {
    total_count: number;
    returned_count: number;
    cache_hit: boolean;
    generated_at: string | null;
  };
}> {
  const searchParams: Record<string, string> = {
    league_id: params.leagueId,
    platform: params.platform,
    user_team_id: params.userTeamId,
  };

  if (params.positionFilter && params.positionFilter.length > 0) {
    searchParams.position_filter = params.positionFilter.join(',');
  }

  if (params.maxResults) {
    searchParams.max_results = params.maxResults.toString();
  }

  if (params.forceRefresh) {
    searchParams.force_refresh = 'true';
  }

  return api
    .get('api/v1/recommendations/waiver', { searchParams })
    .json();
}

/**
 * Get trade recommendations for a league.
 */
export async function getTradeRecommendations(params: {
  leagueId: string;
  platform: 'sleeper' | 'espn';
  userTeamId: string;
  maxResults?: number;
  forceRefresh?: boolean;
}): Promise<{
  recommendations: TradeRecommendation[];
  metadata: {
    total_count: number;
    returned_count: number;
    cache_hit: boolean;
    generated_at: string;
  };
}> {
  const searchParams: Record<string, string> = {
    league_id: params.leagueId,
    platform: params.platform,
    user_team_id: params.userTeamId,
  };

  if (params.maxResults) {
    searchParams.max_results = params.maxResults.toString();
  }

  if (params.forceRefresh) {
    searchParams.force_refresh = 'true';
  }

  return api
    .get('api/v1/recommendations/trades', { searchParams })
    .json();
}

/**
 * List user's configured leagues.
 */
export async function getLeagues(params?: {
  activeOnly?: boolean;
}): Promise<{
  leagues: LeagueConfig[];
  metadata: {
    total_count: number;
    active_only: boolean;
  };
}> {
  const searchParams: Record<string, string> = {};

  if (params?.activeOnly !== undefined) {
    searchParams.active_only = params.activeOnly.toString();
  }

  return api
    .get('api/v1/leagues', { searchParams })
    .json();
}

/**
 * Add a new league configuration.
 */
export async function addLeague(
  config: LeagueConfigCreate
): Promise<{
  league: LeagueConfig;
  message: string;
}> {
  return api
    .post('api/v1/leagues', { json: config })
    .json();
}

/**
 * Remove a league configuration.
 */
export async function deleteLeague(configId: string): Promise<{
  message: string;
  config_id: string;
  deleted: boolean;
}> {
  return api
    .delete(`api/v1/leagues/${configId}`)
    .json();
}

// ============================================================================
// Error Handling
// ============================================================================

export interface ApiError {
  error: string;
  message: string;
  details?: Record<string, any>;
}

/**
 * Check if error is an API error response.
 */
export function isApiError(error: unknown): error is ApiError {
  return (
    typeof error === 'object' &&
    error !== null &&
    'error' in error &&
    'message' in error
  );
}

/**
 * Extract error message from API error or generic error.
 */
export function getErrorMessage(error: unknown): string {
  if (isApiError(error)) {
    return error.message;
  }

  if (error instanceof Error) {
    return error.message;
  }

  return 'An unexpected error occurred';
}
