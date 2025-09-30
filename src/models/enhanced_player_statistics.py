"""
Enhanced Player Statistics model supporting all 151+ Sleeper API fields.
Maintains backward compatibility with existing 14-field model while providing
comprehensive analytics capabilities through enhanced field set.
"""
from typing import Optional
from pydantic import BaseModel, Field, field_validator, ConfigDict
from enum import Enum


class NFLPosition(str, Enum):
    """NFL player positions"""
    QB = "QB"
    RB = "RB"
    WR = "WR"
    TE = "TE"
    K = "K"
    DEF = "DEF"


class EnhancedPlayerStatistics(BaseModel):
    """
    Enhanced NFL player statistics with all 151+ Sleeper API fields.
    Provides backward compatibility with traditional 14-field model.
    """

    # ==========================================
    # Core Identification Fields (Required)
    # ==========================================
    player_id: str = Field(..., min_length=1, max_length=50, description="Sleeper player identifier")
    player_name: Optional[str] = Field(None, max_length=100, description="Full player name")
    position: Optional[NFLPosition] = Field(None, description="Fantasy position")
    team_id: Optional[str] = Field(None, max_length=10, description="NFL team abbreviation")
    week: int = Field(..., ge=1, le=22, description="Week number")
    season: int = Field(..., ge=2020, description="NFL season year")
    games_played: Optional[int] = Field(None, ge=0, le=1, description="Games played in week")
    gp: Optional[float] = Field(None, ge=0.0, le=1.0, description="Games played (detailed)")

    # ==========================================
    # Traditional Statistics (14 backward-compatible fields)
    # ==========================================
    passing_yards: Optional[float] = Field(None, description="Total passing yards")
    passing_tds: Optional[int] = Field(None, ge=0, description="Passing touchdowns")
    passing_interceptions: Optional[int] = Field(None, ge=0, description="Interceptions thrown")
    passing_attempts: Optional[int] = Field(None, ge=0, description="Pass attempts")
    passing_completions: Optional[int] = Field(None, ge=0, description="Completed passes")
    rushing_yards: Optional[float] = Field(None, description="Total rushing yards")
    rushing_tds: Optional[int] = Field(None, ge=0, description="Rushing touchdowns")
    rushing_attempts: Optional[int] = Field(None, ge=0, description="Rushing attempts")
    rushing_fumbles: Optional[int] = Field(None, ge=0, description="Fumbles lost")
    receiving_yards: Optional[float] = Field(None, ge=0, description="Total receiving yards")
    receiving_tds: Optional[int] = Field(None, ge=0, description="Receiving touchdowns")
    receptions: Optional[int] = Field(None, ge=0, description="Total receptions")
    targets: Optional[int] = Field(None, ge=0, description="Total targets")
    fantasy_points: Optional[float] = Field(None, ge=0, description="Standard fantasy points")

    # ==========================================
    # Enhanced Kicking Statistics (9 new fields)
    # ==========================================
    fga: Optional[int] = Field(None, ge=0, description="Field goal attempts")
    fgm: Optional[int] = Field(None, ge=0, description="Field goals made")
    fgm_40_49: Optional[int] = Field(None, ge=0, description="FG made 40-49 yards")
    fgm_lng: Optional[float] = Field(None, ge=0, description="Longest field goal")
    fgm_pct: Optional[float] = Field(None, ge=0.0, le=100.0, description="Field goal percentage")
    xpa: Optional[int] = Field(None, ge=0, description="Extra point attempts")
    xpm: Optional[int] = Field(None, ge=0, description="Extra points made")
    kick_pts: Optional[float] = Field(None, ge=0, description="Total kicking points")
    fgmiss: Optional[int] = Field(None, ge=0, description="Field goals missed")

    # ==========================================
    # Advanced Passing Metrics (18 new fields)
    # ==========================================
    pass_air_yd: Optional[float] = Field(None, ge=0, description="Air yards (distance ball travels)")
    pass_lng: Optional[float] = Field(None, ge=0, description="Longest completion")
    pass_rtg: Optional[float] = Field(None, ge=0.0, le=158.3, description="Passer rating")
    pass_ypa: Optional[float] = Field(None, description="Yards per attempt")
    pass_ypc: Optional[float] = Field(None, description="Yards per completion")
    pass_sack: Optional[int] = Field(None, ge=0, description="Times sacked")
    pass_sack_yds: Optional[float] = Field(None, description="Sack yards lost")
    cmp_pct: Optional[float] = Field(None, ge=0.0, le=100.0, description="Completion percentage")
    qb_hit: Optional[int] = Field(None, ge=0, description="QB hits taken")
    pass_fd: Optional[int] = Field(None, ge=0, description="First downs passing")
    pass_inc: Optional[int] = Field(None, ge=0, description="Incomplete passes")
    pass_rz_att: Optional[int] = Field(None, ge=0, description="Red zone pass attempts")
    pass_td_lng: Optional[float] = Field(None, ge=0, description="Longest TD pass")
    pass_rush_yd: Optional[float] = Field(None, description="Yards gained rushing while passing")
    penalty: Optional[int] = Field(None, ge=0, description="Penalties caused")
    penalty_yd: Optional[float] = Field(None, description="Penalty yards")
    bonus_fd_qb: Optional[int] = Field(None, ge=0, description="Bonus first down points (QB)")
    anytime_tds: Optional[int] = Field(None, ge=0, description="Any time TDs scored")

    # ==========================================
    # Advanced Rushing Metrics (15 new fields)
    # ==========================================
    rush_lng: Optional[float] = Field(None, ge=0, description="Longest rush")
    rush_ypa: Optional[float] = Field(None, description="Yards per attempt")
    rush_fd: Optional[int] = Field(None, ge=0, description="First downs rushing")
    rush_btkl: Optional[int] = Field(None, ge=0, description="Broken tackles")
    rush_yac: Optional[float] = Field(None, ge=0, description="Yards after contact")
    rush_tkl_loss: Optional[int] = Field(None, ge=0, description="Tackles for loss")
    rush_tkl_loss_yd: Optional[float] = Field(None, description="TFL yards lost")
    rush_rz_att: Optional[int] = Field(None, ge=0, description="Red zone rush attempts")
    rush_td_lng: Optional[float] = Field(None, ge=0, description="Longest TD rush")
    rush_rec_yd: Optional[float] = Field(None, description="Combined rush/rec yards")
    bonus_rush_yd_100: Optional[int] = Field(None, ge=0, description="100+ yard game bonus")
    bonus_rec_rb: Optional[int] = Field(None, ge=0, description="Reception bonus (RB)")
    bonus_rush_rec_yd_100: Optional[int] = Field(None, ge=0, description="100+ combined yards bonus")
    first_td: Optional[int] = Field(None, ge=0, description="First TD of game")
    td: Optional[int] = Field(None, ge=0, description="Total touchdowns")

    # ==========================================
    # Advanced Receiving Metrics (20 new fields)
    # ==========================================
    rec_lng: Optional[float] = Field(None, ge=0, description="Longest reception")
    rec_ypr: Optional[float] = Field(None, description="Yards per reception")
    rec_air_yd: Optional[float] = Field(None, description="Air yards received (can be negative)")
    rec_drop: Optional[int] = Field(None, ge=0, description="Dropped passes")
    rec_fd: Optional[int] = Field(None, ge=0, description="First downs receiving")
    rec_0_4: Optional[int] = Field(None, ge=0, description="Receptions 0-4 yards")
    rec_5_9: Optional[int] = Field(None, ge=0, description="Receptions 5-9 yards")
    rec_10_19: Optional[int] = Field(None, ge=0, description="Receptions 10-19 yards")
    rec_20_29: Optional[int] = Field(None, ge=0, description="Receptions 20-29 yards")
    rec_30_39: Optional[int] = Field(None, ge=0, description="Receptions 30-39 yards")
    rec_rz_tgt: Optional[int] = Field(None, ge=0, description="Red zone targets")
    rec_td_lng: Optional[float] = Field(None, ge=0, description="Longest TD reception")
    rec_yar: Optional[float] = Field(None, description="Yards after reception")
    rec_ypt: Optional[float] = Field(None, description="Yards per target")
    bonus_rec_te: Optional[int] = Field(None, ge=0, description="Reception bonus (TE)")
    bonus_rec_wr: Optional[int] = Field(None, ge=0, description="Reception bonus (WR)")
    rec_tgt: Optional[int] = Field(None, ge=0, description="Targets received")
    fum: Optional[int] = Field(None, ge=0, description="Fumbles (all types)")
    receiving_fumbles: Optional[int] = Field(None, ge=0, description="Receiving fumbles specifically")
    gms_active: Optional[int] = Field(None, ge=0, description="Games active")

    # ==========================================
    # Snap Count & Usage (8 new fields)
    # ==========================================
    off_snp: Optional[int] = Field(None, ge=0, description="Offensive snaps played")
    def_snp: Optional[int] = Field(None, ge=0, description="Defensive snaps played")
    st_snp: Optional[int] = Field(None, ge=0, description="Special teams snaps")
    tm_off_snp: Optional[int] = Field(None, ge=0, description="Team total offensive snaps")
    tm_def_snp: Optional[int] = Field(None, ge=0, description="Team total defensive snaps")
    tm_st_snp: Optional[int] = Field(None, ge=0, description="Team total ST snaps")
    gs: Optional[int] = Field(None, ge=0, description="Games started")

    # ==========================================
    # Special Teams (12 new fields)
    # ==========================================
    kr: Optional[int] = Field(None, ge=0, description="Kick returns")
    kr_yd: Optional[float] = Field(None, description="Kick return yards")
    kr_lng: Optional[float] = Field(None, ge=0, description="Longest kick return")
    kr_ypa: Optional[float] = Field(None, description="Kick return yards per attempt")
    pr: Optional[int] = Field(None, ge=0, description="Punt returns")
    pr_yd: Optional[float] = Field(None, description="Punt return yards")
    pr_lng: Optional[float] = Field(None, ge=0, description="Longest punt return")
    pr_ypa: Optional[float] = Field(None, description="Punt return yards per attempt")
    punts: Optional[int] = Field(None, ge=0, description="Punts")
    punt_yds: Optional[float] = Field(None, description="Punt yards")
    punt_net_yd: Optional[float] = Field(None, description="Net punt yards")
    punt_in_20: Optional[int] = Field(None, ge=0, description="Punts inside 20")

    # ==========================================
    # Defensive/IDP Statistics (25 new fields)
    # ==========================================
    idp_tkl: Optional[int] = Field(None, ge=0, description="Individual tackles")
    idp_tkl_solo: Optional[int] = Field(None, ge=0, description="Solo tackles")
    idp_tkl_ast: Optional[int] = Field(None, ge=0, description="Tackle assists")
    idp_tkl_loss: Optional[int] = Field(None, ge=0, description="Tackles for loss")
    idp_sack: Optional[int] = Field(None, ge=0, description="Sacks")
    idp_sack_yd: Optional[float] = Field(None, description="Sack yards")
    idp_int: Optional[int] = Field(None, ge=0, description="Interceptions")
    idp_int_ret_yd: Optional[float] = Field(None, description="INT return yards")
    idp_pass_def: Optional[int] = Field(None, ge=0, description="Pass deflections")
    idp_qb_hit: Optional[int] = Field(None, ge=0, description="QB hits")
    tkl: Optional[int] = Field(None, ge=0, description="Total tackles")
    tkl_ast: Optional[int] = Field(None, ge=0, description="Tackle assists")
    tkl_loss: Optional[int] = Field(None, ge=0, description="Tackles for loss")
    tkl_solo: Optional[int] = Field(None, ge=0, description="Solo tackles")
    tkl_solo_misc: Optional[int] = Field(None, ge=0, description="Miscellaneous solo tackles")
    sack: Optional[int] = Field(None, ge=0, description="Sacks (general)")
    sack_yd: Optional[float] = Field(None, description="Sack yards (general)")
    def_int: Optional[int] = Field(None, ge=0, description="Interceptions (general)")
    def_int_ret_yd: Optional[float] = Field(None, description="INT return yards (general)")
    def_pass_def: Optional[int] = Field(None, ge=0, description="Pass deflections (defense)")
    def_3_and_out: Optional[int] = Field(None, ge=0, description="3-and-outs forced")
    def_forced_punts: Optional[int] = Field(None, ge=0, description="Forced punts")
    def_st_tkl_solo: Optional[int] = Field(None, ge=0, description="ST solo tackles")
    st_tkl_solo: Optional[int] = Field(None, ge=0, description="Special teams tackles")
    bonus_tkl_10p: Optional[int] = Field(None, ge=0, description="10+ tackle bonus")

    # ==========================================
    # Position Rankings & Fantasy (8 new fields)
    # ==========================================
    pos_rank_std: Optional[float] = Field(None, ge=1, description="Position rank (standard)")
    pos_rank_ppr: Optional[float] = Field(None, ge=1, description="Position rank (PPR)")
    pos_rank_half_ppr: Optional[float] = Field(None, ge=1, description="Position rank (half-PPR)")
    pts_std: Optional[float] = Field(None, description="Standard scoring points")
    pts_ppr: Optional[float] = Field(None, description="PPR scoring points")
    pts_half_ppr: Optional[float] = Field(None, description="Half-PPR scoring points")
    pts_idp: Optional[float] = Field(None, description="IDP scoring points")
    fan_pts_allow: Optional[float] = Field(None, description="Fantasy points allowed")

    # ==========================================
    # Sleeper API Native Fields (direct mapping)
    # ==========================================
    pass_yd: Optional[float] = Field(None, description="Passing yards (Sleeper native)")
    pass_td: Optional[int] = Field(None, ge=0, description="Passing touchdowns (Sleeper native)")
    pass_int: Optional[int] = Field(None, ge=0, description="Interceptions (Sleeper native)")
    pass_att: Optional[int] = Field(None, ge=0, description="Pass attempts (Sleeper native)")
    pass_cmp: Optional[int] = Field(None, ge=0, description="Pass completions (Sleeper native)")
    rush_yd: Optional[float] = Field(None, description="Rushing yards (Sleeper native)")
    rush_td: Optional[int] = Field(None, ge=0, description="Rushing touchdowns (Sleeper native)")
    rush_att: Optional[int] = Field(None, ge=0, description="Rushing attempts (Sleeper native)")
    rec_yd: Optional[float] = Field(None, ge=0, description="Receiving yards (Sleeper native)")
    rec_td: Optional[int] = Field(None, ge=0, description="Receiving touchdowns (Sleeper native)")
    rec: Optional[int] = Field(None, ge=0, description="Receptions (Sleeper native)")

    @field_validator('fgm_pct', 'cmp_pct', mode='before')
    @classmethod
    def validate_percentages(cls, v):
        """Validate percentage fields are within 0-100 range"""
        if v is not None and (v < 0.0 or v > 100.0):
            raise ValueError('Percentage must be between 0.0 and 100.0')
        return v

    @field_validator('pass_rtg', mode='before')
    @classmethod
    def validate_passer_rating(cls, v):
        """Validate passer rating is within valid NFL range"""
        if v is not None and (v < 0.0 or v > 158.3):
            raise ValueError('Passer rating must be between 0.0 and 158.3')
        return v

    @field_validator('week', mode='before')
    @classmethod
    def validate_week(cls, v):
        """Validate week is within valid range"""
        if v is not None and (v < 1 or v > 22):
            raise ValueError('Week must be between 1 and 22')
        return v

    @field_validator('season', mode='before')
    @classmethod
    def validate_season(cls, v):
        """Validate season is not too old"""
        if v is not None and v < 2020:
            raise ValueError('Season must be 2020 or later')
        return v

    @field_validator('*', mode='before')
    @classmethod
    def handle_nan_values(cls, v):
        """Convert NaN values to None for proper Optional field handling."""
        import math
        if isinstance(v, float) and math.isnan(v):
            return None
        return v

    model_config = ConfigDict(
        use_enum_values=True,
        validate_assignment=True,
        extra="allow"  # Allow additional fields as Sleeper API evolves
    )

    def __str__(self) -> str:
        """String representation"""
        return f"EnhancedPlayerStatistics(player_id={self.player_id}, week={self.week}, season={self.season})"

    def __repr__(self) -> str:
        """Debug representation"""
        return self.__str__()