export interface TeamStanding {
  teamId: string;
  teamName: string;
  wins: number;
  losses: number;
  ties: number;
  pointsFor: number;
  pointsAgainst: number;
  rank: number;
}

export interface WeeklyLeaders {
  topScoringTeam: {
    teamId: string;
    teamName: string;
    points: number;
  };
  topScoringPlayer: {
    playerId: string;
    playerName: string;
    position: string;
    points: number;
  };
  mostTransactions: {
    teamId: string;
    teamName: string;
    transactionCount: number;
  };
}

export interface SeasonLeaders {
  highestTotalPoints: TeamStanding;
  mostWins: TeamStanding;
  mostTransactions: {
    teamId: string;
    teamName: string;
    totalTransactions: number;
  };
}

export interface PlayoffPicture {
  playoffTeams: string[];
  playoffCutoff: number;
  clinched: string[];
  eliminated: string[];
}

export interface HeadToHeadRecord {
  team1Id: string;
  team1Name: string;
  team2Id: string;
  team2Name: string;
  team1Wins: number;
  team2Wins: number;
  ties: number;
}

export interface LeagueStatisticsData {
  leagueId: string;
  leagueName: string;
  currentWeek: number;
  standings: TeamStanding[];
  weeklyLeaders: WeeklyLeaders;
  seasonLeaders: SeasonLeaders;
  playoffPicture: PlayoffPicture;
  headToHead: HeadToHeadRecord[];
}
