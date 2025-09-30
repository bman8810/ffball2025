# Data Model: Enhanced Player Statistics

## Entity Definitions

### Enhanced Player Statistics
**Purpose**: Comprehensive NFL player statistics record with all 151+ Sleeper API fields
**Lifecycle**: Created weekly, immutable once materialized
**Relationships**: One-to-many with Migration Records, belongs to Season/Week partition

**Core Fields (maintained for backward compatibility)**:
```
player_id: str              # Sleeper player identifier
player_name: str            # Full player name
position: str               # Fantasy position (QB, RB, WR, TE, K)
team_id: str               # NFL team abbreviation
week: int                  # Week number (1-18/22)
season: int                # NFL season year
games_played: int          # Games played in week (0-1)
```

**Traditional Statistics (existing 14 fields)**:
```
passing_yards: float       # Total passing yards
passing_tds: int          # Passing touchdowns
passing_interceptions: int # Interceptions thrown
passing_attempts: int     # Pass attempts
passing_completions: int  # Completed passes
rushing_yards: float      # Total rushing yards
rushing_tds: int         # Rushing touchdowns
rushing_attempts: int    # Rushing attempts (carries)
rushing_fumbles: int     # Fumbles lost
receiving_yards: float   # Total receiving yards
receiving_tds: int       # Receiving touchdowns
receptions: int          # Total receptions
targets: int             # Total targets
fantasy_points: float    # Standard fantasy points
fantasy_points_ppr: float # PPR fantasy points
```

**Enhanced Kicking Statistics (9 new fields)**:
```
fga: int                 # Field goal attempts
fgm: int                 # Field goals made
fgm_40_49: int          # FG made 40-49 yards
fgm_lng: float          # Longest field goal
fgm_pct: float          # Field goal percentage
xpa: int                # Extra point attempts
xpm: int                # Extra points made
kick_pts: float         # Total kicking points
fgmiss: int             # Field goals missed
```

**Advanced Passing Metrics (18 new fields)**:
```
pass_air_yd: float      # Air yards (distance ball travels)
pass_lng: float         # Longest completion
pass_rtg: float         # Passer rating
pass_ypa: float         # Yards per attempt
pass_ypc: float         # Yards per completion
pass_sack: int          # Times sacked
pass_sack_yds: float    # Sack yards lost
cmp_pct: float          # Completion percentage
qb_hit: int             # QB hits taken
pass_fd: int            # First downs passing
pass_inc: int           # Incomplete passes
pass_rz_att: int        # Red zone pass attempts
pass_td_lng: float      # Longest TD pass
pass_rush_yd: float     # Yards gained rushing while passing
penalty: int            # Penalties caused
penalty_yd: float       # Penalty yards
bonus_fd_qb: int        # Bonus first down points (QB)
anytime_tds: int        # Any time TDs scored
```

**Advanced Rushing Metrics (15 new fields)**:
```
rush_lng: float         # Longest rush
rush_ypa: float         # Yards per attempt
rush_fd: int            # First downs rushing
rush_btkl: int          # Broken tackles
rush_yac: float         # Yards after contact
rush_tkl_loss: int      # Tackles for loss
rush_tkl_loss_yd: float # TFL yards lost
rush_rz_att: int        # Red zone rush attempts
rush_td_lng: float      # Longest TD rush
rush_rec_yd: float      # Combined rush/rec yards
bonus_rush_yd_100: int  # 100+ yard game bonus
bonus_rec_rb: int       # Reception bonus (RB)
bonus_rush_rec_yd_100: int # 100+ combined yards bonus
first_td: int           # First TD of game
td: int                 # Total touchdowns
```

**Advanced Receiving Metrics (20 new fields)**:
```
rec_lng: float          # Longest reception
rec_ypr: float          # Yards per reception
rec_air_yd: float       # Air yards received
rec_drop: int           # Dropped passes
rec_fd: int             # First downs receiving
rec_0_4: int            # Receptions 0-4 yards
rec_5_9: int            # Receptions 5-9 yards
rec_10_19: int          # Receptions 10-19 yards
rec_20_29: int          # Receptions 20-29 yards
rec_30_39: int          # Receptions 30-39 yards
rec_rz_tgt: int         # Red zone targets
rec_td_lng: float       # Longest TD reception
rec_yar: float          # Yards after reception
rec_ypt: float          # Yards per target
bonus_rec_te: int       # Reception bonus (TE)
bonus_rec_wr: int       # Reception bonus (WR)
rec_tgt: int            # Targets received
fum: int                # Fumbles (all types)
receiving_fumbles: int  # Receiving fumbles specifically
gms_active: int         # Games active
```

**Snap Count & Usage (8 new fields)**:
```
off_snp: int            # Offensive snaps played
def_snp: int            # Defensive snaps played
st_snp: int             # Special teams snaps
tm_off_snp: int         # Team total offensive snaps
tm_def_snp: int         # Team total defensive snaps
tm_st_snp: int          # Team total ST snaps
gs: int                 # Games started
gp: int                 # Games played (detailed)
```

**Special Teams (12 new fields)**:
```
kr: int                 # Kick returns
kr_yd: float            # Kick return yards
kr_lng: float           # Longest kick return
kr_ypa: float           # Kick return yards per attempt
pr: int                 # Punt returns
pr_yd: float            # Punt return yards
pr_lng: float           # Longest punt return
pr_ypa: float           # Punt return yards per attempt
punts: int              # Punts
punt_yds: float         # Punt yards
punt_net_yd: float      # Net punt yards
punt_in_20: int         # Punts inside 20
```

**Defensive/IDP Statistics (25 new fields)**:
```
idp_tkl: int            # Individual tackles
idp_tkl_solo: int       # Solo tackles
idp_tkl_ast: int        # Tackle assists
idp_tkl_loss: int       # Tackles for loss
idp_sack: int           # Sacks
idp_sack_yd: float      # Sack yards
idp_int: int            # Interceptions
idp_int_ret_yd: float   # INT return yards
idp_pass_def: int       # Pass deflections
idp_qb_hit: int         # QB hits
tkl: int                # Total tackles
tkl_ast: int            # Tackle assists
tkl_loss: int           # Tackles for loss
tkl_solo: int           # Solo tackles
tkl_solo_misc: int      # Miscellaneous solo tackles
sack: int               # Sacks (general)
sack_yd: float          # Sack yards (general)
int: int                # Interceptions (general)
int_ret_yd: float       # INT return yards (general)
def_pass_def: int       # Pass deflections (defense)
def_3_and_out: int      # 3-and-outs forced
def_forced_punts: int   # Forced punts
def_st_tkl_solo: int    # ST solo tackles
st_tkl_solo: int        # Special teams tackles
bonus_tkl_10p: int      # 10+ tackle bonus
```

**Position Rankings & Fantasy (8 new fields)**:
```
pos_rank_std: float     # Position rank (standard)
pos_rank_ppr: float     # Position rank (PPR)
pos_rank_half_ppr: float # Position rank (half-PPR)
pts_std: float          # Standard scoring points
pts_ppr: float          # PPR scoring points
pts_half_ppr: float     # Half-PPR scoring points
pts_idp: float          # IDP scoring points
fan_pts_allow: float    # Fantasy points allowed
```

**Validation Rules**:
- Yards/points fields: ≥ 0.0 (can be negative for sacks/losses)
- Count fields: ≥ 0
- Percentages: 0.0 ≤ value ≤ 100.0
- Player ID: Non-empty string, max 50 chars
- Position: Must be in {QB, RB, WR, TE, K}
- Week: 1 ≤ value ≤ 22
- Season: ≥ 2020

**State Transitions**:
```
DRAFT → VALIDATED → MATERIALIZED → ARCHIVED
```

### Migration Record
**Purpose**: Track migration status and validation results per season/week
**Lifecycle**: Created during migration, updated with progress, retained for audit

**Fields**:
```
migration_id: str           # Unique migration identifier
season: int                # NFL season being migrated
week: int                  # Week being migrated (optional, null = full season)
source_type: str           # "nfl_data_py" or "sleeper"
status: str                # "pending", "in_progress", "completed", "failed"
records_processed: int     # Number of player records
records_validated: int     # Successfully validated records
validation_score: float    # Data consistency score (0.0-1.0)
correlation_metrics: dict  # Field-by-field correlation data
error_count: int           # Number of errors encountered
error_details: list        # Detailed error information
started_at: datetime       # Migration start timestamp
completed_at: datetime     # Migration completion timestamp
data_hash: str             # Hash of migrated data for integrity
```

**Validation Rules**:
- Status: Must be in predefined enum
- Validation score: 0.0 ≤ value ≤ 1.0
- Record counts: ≥ 0
- Timestamps: completed_at ≥ started_at

### Data Source Metadata
**Purpose**: Audit trail and transparency for analytics workflows
**Lifecycle**: Created with every data fetch, immutable

**Fields**:
```
metadata_id: str           # Unique metadata identifier
source_name: str           # "sleeper_api", "nfl_data_py", etc.
endpoint: str              # API endpoint used
fetch_timestamp: datetime  # When data was fetched
response_time_ms: int      # API response time
record_count: int          # Number of records returned
data_freshness: str        # "real_time", "cached", "historical"
api_version: str           # API version used
rate_limit_remaining: int  # Remaining API calls
validation_status: str     # "passed", "failed", "warnings"
cache_hit: bool            # Whether data came from cache
checksum: str              # Data integrity checksum
```

**Validation Rules**:
- Response time: ≥ 0
- Record count: ≥ 0
- Freshness: Must be in predefined enum
- Fetch timestamp: Cannot be future

### Field Mapping Schema
**Purpose**: Define relationships between traditional and enhanced fields
**Lifecycle**: Static configuration, versioned changes

**Fields**:
```
mapping_id: str            # Unique mapping identifier
version: str               # Schema version (semver)
traditional_field: str     # Original field name
enhanced_field: str        # New/enhanced field name
field_category: str        # "core", "kicking", "passing", etc.
data_type: str             # "int", "float", "str"
is_backward_compatible: bool # Can existing queries use this?
transformation_rule: str   # How to convert between fields
validation_rule: str       # Field-specific validation
description: str           # Human-readable description
added_in_version: str      # Version when field was added
deprecated_in_version: str # If field was deprecated
```

**Categories**:
- core: Essential identification and game fields
- traditional: Original 14-field model
- kicking: All kicking-related statistics
- passing: Advanced passing metrics
- rushing: Advanced rushing metrics
- receiving: Advanced receiving metrics
- defensive: IDP and defensive statistics
- special_teams: Return and special teams
- efficiency: Rate and efficiency calculations
- situational: Red zone, down/distance specific
- snap_counts: Playing time and usage

## Data Relationships

```
Season (2020-2025)
├── Week (1-18/22)
│   ├── Enhanced Player Statistics (700+ players)
│   ├── Migration Record (1 per source)
│   └── Data Source Metadata (per API call)
└── Field Mapping Schema (versioned, global)
```

## Schema Evolution

**Version 1.0**: Traditional 14-field model
**Version 2.0**: Enhanced 151+ field model with backward compatibility
**Version 2.x**: Incremental field additions as Sleeper API evolves

**Migration Strategy**:
- Additive changes only (no breaking changes)
- Backward compatibility layer maintained
- Version metadata in all records
- Rollback capability via data versioning

## Storage Optimization

**Partitioning Scheme**:
```
/data/enhanced_stats/
├── season=2020/
│   ├── week=01/
│   │   ├── position=QB/
│   │   ├── position=RB/
│   │   └── ...
│   └── week=18/
└── season=2025/
```

**Compression Strategy**:
- Parquet format with snappy compression
- Dictionary encoding for categorical fields
- Delta encoding for numerical sequences
- Estimated 60% size reduction vs JSON

**Query Optimization**:
- Bloom filters on player_id, team_id
- Min/max statistics on numerical fields
- Column pruning for traditional field queries
- Partition elimination by season/week/position