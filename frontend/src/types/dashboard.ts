export interface PlayerStats {
  passingYards?: number;
  passingTDs?: number;
  rushingYards?: number;
  rushingTDs?: number;
  receptions?: number;
  receivingYards?: number;
  receivingTDs?: number;
}

export interface PlayerData {
  playerId: string;
  fullName: string;
  position: string;
  nflTeam: string;
  fantasyPoints: number;
  projectedPoints: number;
  injuryStatus: 'Healthy' | 'Questionable' | 'Doubtful' | 'Out' | 'IR';
  stats: PlayerStats;
}

export interface RosterSlot {
  position: string;
  player: PlayerData | null;
  isLocked: boolean;
}

export interface RosterData {
  teamId: string;
  teamName: string;
  starters: RosterSlot[];
  bench: RosterSlot[];
  ir: RosterSlot[] | null;
  totalPoints: number;
  weeklyRank: number;
}

export interface WaiverPlayerData extends PlayerData {
  availabilityStatus: 'Waiver' | 'FreeAgent';
  waiverPriority: number | null;
  percentOwned: number;
  trendingDirection: 'up' | 'down' | 'stable';
  recommendationScore: number | null;
}

export interface FilterState {
  positionFilter: string[];
  teamFilter: string[];
  availabilityFilter: 'all' | 'waiver' | 'free_agent';
  searchQuery: string;
  sortColumn: keyof WaiverPlayerData;
  sortDirection: 'asc' | 'desc';
  currentPage: number;
  pageSize: number;
}

export interface LeagueOption {
  leagueId: string;
  leagueName: string;
  platform: 'sleeper' | 'espn';
  userTeamId: string;
  isActive: boolean;
}

import { LeagueStatisticsData } from './league-stats';

export interface DashboardView {
  selectedLeagueId: string;
  roster: RosterData;
  waiverWirePlayers: WaiverPlayerData[];
  leagueStats: LeagueStatisticsData;
  lastRefreshTime: Date;
  isLoading: boolean;
  error: string | null;
}
