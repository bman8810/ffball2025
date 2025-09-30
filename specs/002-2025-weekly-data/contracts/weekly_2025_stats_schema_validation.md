# Contract: Weekly 2025 Stats Schema Validation

**Purpose**: Ensure 2025 weekly stats match historical data format
**Validation Engine**: Pydantic + Pandera (existing validation pipeline)
**Target Schema**: 24-column format matching 2020-2024 data

## Schema Contract

**Required Columns** (24 total):
```python
REQUIRED_COLUMNS = [
    'player_id', 'player_name', 'position', 'team_id', 'week', 'season',
    'passing_yards', 'passing_tds', 'passing_interceptions',
    'passing_attempts', 'passing_completions',
    'rushing_yards', 'rushing_tds', 'rushing_attempts', 'rushing_fumbles',
    'receiving_yards', 'receiving_tds', 'receptions', 'targets',
    'fantasy_points', 'fantasy_points_ppr', 'games_played'
]
```

**Data Type Contract**:
```python
COLUMN_TYPES = {
    'player_id': 'string',
    'player_name': 'string',
    'position': 'string',
    'team_id': 'string',
    'week': 'int64',
    'season': 'int64',
    'passing_yards': 'float64',
    'passing_tds': 'int64',
    'passing_interceptions': 'int64',
    'passing_attempts': 'int64',
    'passing_completions': 'int64',
    'rushing_yards': 'float64',
    'rushing_tds': 'int64',
    'rushing_attempts': 'int64',
    'rushing_fumbles': 'int64',
    'receiving_yards': 'float64',
    'receiving_tds': 'int64',
    'receptions': 'int64',
    'targets': 'int64',
    'fantasy_points': 'float64',
    'fantasy_points_ppr': 'float64',
    'games_played': 'int64'
}
```

## Validation Rules

**Value Constraints**:
- `week`: Range 1-22 (regular season + playoffs)
- `season`: Must equal 2025
- `position`: Must be in ['QB', 'RB', 'WR', 'TE', 'K']
- `team_id`: Must be valid NFL team abbreviation
- All stat fields: Non-negative values (>= 0)
- `games_played`: Either 0 or 1 (bye week vs active)

**Data Quality Rules**:
- No duplicate player_id + week combinations
- Fantasy points must be calculated consistently
- Missing stats default to 0.0 (not NULL)
- PPR points >= standard points (due to reception bonus)

**Historical Consistency**:
- Column order must match existing data
- Data types must be compatible with existing analytics
- Null handling must follow same patterns as 2020-2024

## Pydantic Model Contract

**Weekly2025StatsModel**:
```python
class Weekly2025Stats(BaseModel):
    player_id: str = Field(min_length=1, max_length=50)
    player_name: str = Field(min_length=1, max_length=100)
    position: str = Field(regex=r'^(QB|RB|WR|TE|K)$')
    team_id: str = Field(min_length=2, max_length=3)
    week: int = Field(ge=1, le=22)
    season: int = Field(eq=2025)

    # Passing stats
    passing_yards: Optional[float] = Field(ge=0)
    passing_tds: Optional[int] = Field(ge=0)
    passing_interceptions: Optional[int] = Field(ge=0)
    passing_attempts: Optional[int] = Field(ge=0)
    passing_completions: Optional[int] = Field(ge=0)

    # Rushing stats
    rushing_yards: Optional[float] = Field(ge=0)
    rushing_tds: Optional[int] = Field(ge=0)
    rushing_attempts: Optional[int] = Field(ge=0)
    rushing_fumbles: Optional[int] = Field(ge=0)

    # Receiving stats
    receiving_yards: Optional[float] = Field(ge=0)
    receiving_tds: Optional[int] = Field(ge=0)
    receptions: Optional[int] = Field(ge=0)
    targets: Optional[int] = Field(ge=0)

    # Fantasy points
    fantasy_points: Optional[float] = Field(ge=0)
    fantasy_points_ppr: Optional[float] = Field(ge=0)
    games_played: int = Field(ge=0, le=1)

    @validator('fantasy_points_ppr')
    def ppr_points_valid(cls, v, values):
        standard_points = values.get('fantasy_points', 0)
        if v is not None and standard_points is not None:
            assert v >= standard_points, 'PPR points must be >= standard points'
        return v
```

## Pandera Schema Contract

**DataFrame Validation**:
```python
WEEKLY_2025_SCHEMA = pa.DataFrameSchema({
    'player_id': pa.Column(pa.String, checks=pa.Check.str_length(1, 50)),
    'week': pa.Column(pa.Int, checks=pa.Check.in_range(1, 22)),
    'season': pa.Column(pa.Int, checks=pa.Check.eq(2025)),
    'position': pa.Column(pa.String, checks=pa.Check.isin(['QB', 'RB', 'WR', 'TE', 'K'])),
    'fantasy_points': pa.Column(pa.Float, checks=pa.Check.ge(0), nullable=True),
    'fantasy_points_ppr': pa.Column(pa.Float, checks=pa.Check.ge(0), nullable=True),
})
```

## Testing Contract

**Test Data Examples**:
```python
VALID_WEEKLY_RECORD = {
    'player_id': '2449',
    'player_name': 'Josh Allen',
    'position': 'QB',
    'team_id': 'BUF',
    'week': 3,
    'season': 2025,
    'passing_yards': 297.0,
    'passing_tds': 2,
    'passing_interceptions': 0,
    'passing_attempts': 33,
    'passing_completions': 22,
    'rushing_yards': 54.0,
    'rushing_tds': 1,
    'rushing_attempts': 8,
    'rushing_fumbles': 0,
    'receiving_yards': 0.0,
    'receiving_tds': 0,
    'receptions': 0,
    'targets': 0,
    'fantasy_points': 23.1,
    'fantasy_points_ppr': 23.1,
    'games_played': 1
}
```

**Contract Test Scenarios**:
1. **Valid Complete Record**: All fields present and valid
2. **Missing Required Fields**: Player record missing mandatory columns
3. **Invalid Week Range**: Week outside 1-22 range
4. **Invalid Season**: Season not equal to 2025
5. **Negative Stats**: Statistical values below zero
6. **PPR Logic Error**: PPR points less than standard points
7. **Invalid Position**: Position not in fantasy positions
8. **Schema Mismatch**: Wrong data types or column order