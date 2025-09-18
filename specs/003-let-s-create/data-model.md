# Data Model: NFL Data Ingestion System

## Core Entities

### Team
**Purpose**: Represents NFL franchise information and organizational structure

**Fields**:
- `team_id`: str (unique identifier, e.g., "SF", "NE")
- `full_name`: str (e.g., "San Francisco 49ers")
- `short_name`: str (e.g., "49ers")
- `conference`: str ("AFC" | "NFC")
- `division`: str ("North" | "South" | "East" | "West")
- `city`: str (e.g., "San Francisco")
- `stadium`: str (e.g., "Levi's Stadium")
- `bye_week`: int (1-18, week number)
- `founded_year`: int
- `colors`: list[str] (primary team colors)
- `logo_url`: str (team logo image URL)

**Validation Rules**:
- team_id must be valid NFL team abbreviation
- conference must be "AFC" or "NFC"
- division must be valid NFL division name
- bye_week must be between 1-18

**Relationships**:
- One team has many players
- One team has many home games
- One team has many away games

### Player
**Purpose**: Individual NFL athlete with current status and basic information

**Fields**:
- `player_id`: str (unique identifier from nfl-data-py)
- `gsis_id`: str (NFL Game Statistics & Info System ID)
- `sleeper_id`: str (Sleeper platform identifier)
- `full_name`: str (first + last name)
- `first_name`: str
- `last_name`: str
- `position`: str (e.g., "QB", "RB", "WR", "TE", "K", "DEF")
- `position_group`: str ("QB" | "RB" | "WR" | "TE" | "K" | "DEF")
- `team_id`: str (current team, foreign key to Team)
- `jersey_number`: int (0-99)
- `height`: str (e.g., "6-2")
- `weight`: int (pounds)
- `age`: int
- `years_exp`: int (years in NFL)
- `college`: str
- `status`: str ("Active" | "Inactive" | "PUP" | "IR" | "Suspended")
- `rookie_year`: int
- `updated_at`: datetime (last data refresh)

**Validation Rules**:
- player_id must be unique and non-null
- position must be valid NFL position
- team_id must reference valid team
- jersey_number must be 0-99
- status must be valid player status

**Relationships**:
- Many players belong to one team
- One player has many statistics records
- One player has many injury reports

### Game
**Purpose**: Scheduled NFL matchup with date, location, and results when complete

**Fields**:
- `game_id`: str (unique identifier, format: season_week_away_home)
- `season`: int (e.g., 2024)
- `week`: int (1-22, includes playoffs)
- `game_date`: date
- `game_time`: time
- `home_team_id`: str (foreign key to Team)
- `away_team_id`: str (foreign key to Team)
- `stadium`: str
- `is_playoff`: bool
- `weather_description`: str (for outdoor games)
- `temperature`: int (Fahrenheit, for outdoor games)
- `wind_speed`: int (mph, for outdoor games)
- `humidity`: int (percentage, for outdoor games)
- `game_status`: str ("Scheduled" | "In Progress" | "Final" | "Cancelled")
- `home_score`: int (null until game complete)
- `away_score`: int (null until game complete)
- `winner_id`: str (team_id of winner, null until complete)

**Validation Rules**:
- game_id must be unique format
- season must be current or future
- week must be 1-22
- home_team_id != away_team_id
- scores only valid when game_status = "Final"

**Relationships**:
- One game has one home team
- One game has one away team
- One game has many player statistics
- One game has many vegas lines

### PlayerStatistics
**Purpose**: Performance metrics for a player in a specific game

**Fields**:
- `stat_id`: str (unique identifier)
- `player_id`: str (foreign key to Player)
- `game_id`: str (foreign key to Game)
- `season`: int
- `week`: int
- `position`: str (player position during game)
- `team_id`: str (team player was on during game)

**Passing Stats**:
- `passing_attempts`: int
- `passing_completions`: int
- `passing_yards`: int
- `passing_touchdowns`: int
- `interceptions`: int
- `sacks_taken`: int
- `sack_yards_lost`: int

**Rushing Stats**:
- `rushing_attempts`: int
- `rushing_yards`: int
- `rushing_touchdowns`: int
- `longest_rush`: int

**Receiving Stats**:
- `targets`: int
- `receptions`: int
- `receiving_yards`: int
- `receiving_touchdowns`: int
- `longest_reception`: int

**Fantasy Points**:
- `fantasy_points_ppr`: float (points in PPR scoring)
- `fantasy_points_standard`: float (points in standard scoring)
- `fantasy_points_half_ppr`: float (points in 0.5 PPR scoring)

**Validation Rules**:
- completions <= attempts
- sacks_taken and sack_yards_lost must be consistent
- fantasy points must be calculated correctly

**Relationships**:
- Many statistics belong to one player
- Many statistics belong to one game

### VegasLine
**Purpose**: Betting information for games from sportsbooks

**Fields**:
- `line_id`: str (unique identifier)
- `game_id`: str (foreign key to Game)
- `sportsbook`: str (e.g., "DraftKings", "FanDuel", "BetMGM")
- `line_type`: str ("spread" | "total" | "moneyline")
- `home_line`: float (point spread from home team perspective)
- `away_line`: float (point spread from away team perspective)
- `total_points`: float (over/under total)
- `home_odds`: int (e.g., -110, +150)
- `away_odds`: int
- `over_odds`: int
- `under_odds`: int
- `line_movement`: float (change from opening line)
- `timestamp`: datetime (when line was captured)
- `is_live`: bool (live vs pre-game line)

**Validation Rules**:
- home_line + away_line should equal 0 for spreads
- odds should be in valid format (-999 to +9999)
- total_points should be positive
- timestamp must be before or during game

**Relationships**:
- Many vegas lines belong to one game

### InjuryReport
**Purpose**: Player health status and availability information

**Fields**:
- `report_id`: str (unique identifier)
- `player_id`: str (foreign key to Player)
- `report_date`: date
- `injury_type`: str (e.g., "Knee", "Ankle", "Concussion", "Illness")
- `injury_detail`: str (specific description)
- `practice_status`: str ("Full" | "Limited" | "Did Not Participate" | "N/A")
- `game_status`: str ("Probable" | "Questionable" | "Doubtful" | "Out" | "IR")
- `week`: int (NFL week number)
- `season`: int
- `estimated_return`: date (nullable)
- `severity`: str ("Minor" | "Moderate" | "Major")
- `source`: str ("NFL" | "Team" | "Sleeper" | "Beat Reporter")

**Validation Rules**:
- report_date must be current season
- practice_status and game_status must be valid values
- severity must be valid category

**Relationships**:
- Many injury reports belong to one player

### WeatherCondition
**Purpose**: Environmental factors affecting outdoor games

**Fields**:
- `weather_id`: str (unique identifier)
- `game_id`: str (foreign key to Game)
- `temperature`: int (Fahrenheit)
- `feels_like`: int (apparent temperature)
- `humidity`: int (percentage 0-100)
- `wind_speed`: int (mph)
- `wind_direction`: str (e.g., "N", "NE", "E")
- `wind_gust`: int (mph, maximum gust)
- `precipitation_chance`: int (percentage 0-100)
- `precipitation_type`: str ("None" | "Rain" | "Snow" | "Sleet")
- `visibility`: int (miles)
- `weather_description`: str (e.g., "Clear", "Partly Cloudy", "Overcast")
- `is_dome`: bool (indoor vs outdoor stadium)
- `forecast_time`: datetime (when forecast was generated)

**Validation Rules**:
- temperature should be reasonable range (-20 to 120°F)
- humidity, precipitation_chance should be 0-100
- wind_speed should be non-negative
- is_dome=True should have minimal weather impact

**Relationships**:
- Many weather conditions belong to one game

## Data Source Mapping

### Source Priorities by Domain
Based on the Data Coverage Matrix from the specification:

**Teams**: nfl-data-py (Primary) → Sleeper API (Backup)
**Players**: nfl-data-py (Primary) → Sleeper API (Backup)
**Schedule**: nfl-data-py (Primary) → The Odds API (Games only)
**Stats**: nfl-data-py (Primary) → Sleeper API (Backup)
**Results**: nfl-data-py (Primary) → The Odds API (Scores)
**Vegas Lines**: The Odds API (Primary) → No backup
**Injuries**: Sleeper API (Primary) → nfl-data-py (Limited)
**Weather**: nfl-data-py (Basic) → No backup

### Field Mapping by Source

**nfl-data-py**:
- Provides comprehensive historical and current season data
- Strong for: teams, players, detailed stats, game results
- Maps directly to most entity fields
- Limited injury and weather data

**The Odds API**:
- Specialized for betting data and basic game info
- Maps to: VegasLine entity, basic Game info
- Real-time line updates
- Historical line movement data

**Sleeper API**:
- Best for current player status and injuries
- Maps to: InjuryReport entity, current Player status
- Real-time injury updates
- Good backup for basic team/player info

## Schema Evolution Strategy

### Versioning Approach
- Schema version tracked in metadata
- Backward compatibility for 2 versions
- Migration scripts for breaking changes
- Field additions are non-breaking

### Data Quality Validation
- Pandera schemas for each entity
- Cross-source consistency checks
- Automated data profiling
- Anomaly detection alerts

### Storage Partitioning
```
data/
├── teams/season=2024/
├── players/season=2024/week=1/
├── games/season=2024/week=1/
├── stats/season=2024/week=1/position=QB/
├── vegas_lines/date=2024-09-16/sportsbook=DraftKings/
├── injuries/date=2024-09-16/
└── weather/season=2024/week=1/
```

This partitioning strategy enables:
- Efficient incremental updates
- Fast querying by time periods
- Easy data retention policies
- Parallel processing capabilities