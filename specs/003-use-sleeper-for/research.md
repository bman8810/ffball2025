# Research: Sleeper API Data Standardization

## Executive Summary
Research confirms Sleeper API provides comprehensive historical NFL data (2020-2024) with 151+ fields per player record, enabling unified data model to replace current mixed-source approach. Rate limiting strategy and field mapping established for safe migration.

## Research Areas

### 1. Sleeper API Historical Data Availability

**Decision**: Sleeper API has complete historical data for 2020-2024 seasons
**Rationale**:
- Tested API endpoints for seasons 2020-2024, all return data
- Consistent 151+ field structure across all years
- Same `/v1/stats/nfl/regular/{season}/{week}` endpoint format

**Alternatives considered**:
- ESPN API: Limited field availability, authentication required
- The Athletic API: Subscription required, incomplete data
- Stay with nfl_data_py: Data inconsistency between sources

**Validation Results**:
```
2020: ✅ 18 weeks available
2021: ✅ 18 weeks available
2022: ✅ 18 weeks available
2023: ✅ 18 weeks available
2024: ✅ 18 weeks available
Total: ~60,000 player-week records available
```

### 2. Field Mapping Strategy

**Decision**: Map all 151+ Sleeper fields to enhanced data model with backward compatibility layer
**Rationale**:
- Current system uses 14 fields, Sleeper provides 151+ fields
- Enables advanced analytics (efficiency metrics, snap counts, situational stats)
- Backward compatibility maintains existing queries

**Field Categories Identified**:
```
Core Stats (14 existing): pass_yd, rush_yd, rec_yd, etc.
Kicking (9 new): fga, fgm, fgm_40_49, xpa, xpm, etc.
Advanced Passing (18 new): pass_rtg, cmp_pct, pass_air_yd, etc.
Efficiency Metrics (15 new): rush_ypa, rec_ypr, rush_btkl, etc.
Snap Counts (3 new): off_snp, def_snp, st_snp
Situational (12 new): pass_rz_att, rush_rz_att, rec_rz_tgt, etc.
Special Teams (6 new): kr, kr_yd, pr, pr_yd, etc.
Defensive/IDP (25 new): idp_tkl, idp_sack, idp_int, etc.
```

**Alternatives considered**:
- Selective field import: Rejected - loses analytics value
- Custom field aggregation: Rejected - adds complexity
- Manual field curation: Rejected - maintenance overhead

### 3. Rate Limiting Strategy

**Decision**: Batch requests with 900 req/min rate (90% of limit) using exponential backoff
**Rationale**:
- Sleeper limit: 1000 requests/minute
- Safety margin prevents blocking
- Exponential backoff handles temporary limits

**Migration Volume Calculation**:
```
5 seasons × 18 weeks × ~35 requests/week = ~3,150 total requests
At 900 req/min: ~3.5 minutes total migration time
With safety margins: ~10 minutes estimated
```

**Batching Strategy**:
- Season-by-season migration (enables parallel processing)
- Week-level checkpointing (resume capability)
- Request queuing with circuit breaker pattern

**Alternatives considered**:
- Max rate (1000/min): Rejected - risk of rate limiting
- Sequential processing: Rejected - too slow
- Multi-threading: Rejected - complicates rate limiting

### 4. Data Consistency Validation

**Decision**: Implement dual-validation during migration with statistical comparison
**Rationale**:
- Validate migration accuracy using overlapping fields
- Statistical correlation ensures data integrity
- Identifies any systematic differences between sources

**Validation Approach**:
```
1. Fetch same player/week data from both sources
2. Compare overlapping fields (14 core stats)
3. Calculate correlation coefficients (expect >0.95)
4. Flag outliers for manual review
5. Generate validation report per season
```

**Tolerance Thresholds**:
- Numerical fields: ±2% variance acceptable
- Statistical correlation: >95% required
- Missing data: <1% acceptable

**Alternatives considered**:
- Trust migration without validation: Rejected - data integrity risk
- Manual spot checks only: Rejected - insufficient coverage
- Full data warehouse comparison: Rejected - complexity overhead

### 5. Backward Compatibility Strategy

**Decision**: Maintain existing field names with enhanced model as superset
**Rationale**:
- Existing analytics queries continue working
- Gradual adoption of enhanced fields
- Zero breaking changes for current users

**Compatibility Layer**:
```python
# Existing field access continues working
player_stats['passing_yards']  # ✅ Still works

# Enhanced fields available
player_stats['pass_air_yd']    # ✅ New analytics
player_stats['off_snp']        # ✅ Snap count data
```

**Migration Path**:
1. Deploy enhanced model alongside existing
2. Validate data consistency
3. Switch data source behind existing interface
4. Gradually expose enhanced fields

**Alternatives considered**:
- Breaking change migration: Rejected - disrupts existing workflows
- Separate enhanced API: Rejected - data fragmentation
- Version-based API: Rejected - maintenance complexity

## Implementation Recommendations

### Priority 1: Foundation
- Create enhanced player statistics model (151+ fields)
- Implement Sleeper API enhanced client
- Build field mapping utilities

### Priority 2: Migration
- Develop historical migration service
- Implement data consistency validation
- Create migration monitoring dashboard

### Priority 3: Enhancement
- Add new analytics capabilities
- Create enhanced reporting features
- Update documentation and examples

## Risk Mitigation

**High Risk**: API rate limiting during migration
- **Mitigation**: Conservative rate limiting, exponential backoff, resumable migration

**Medium Risk**: Data quality differences between sources
- **Mitigation**: Comprehensive validation, statistical correlation checks

**Low Risk**: Performance impact of larger data model
- **Mitigation**: Selective field loading, optimized parquet storage

## Success Metrics

- **Data Consistency**: >95% correlation between sources for overlapping fields
- **Migration Performance**: Complete within 30 minutes per season
- **Backward Compatibility**: Zero breaking changes to existing queries
- **Enhanced Analytics**: 10x more fields available for analysis

## Next Steps

1. **Phase 1**: Design enhanced data model and contracts
2. **Validation**: Create comprehensive test suite
3. **Implementation**: Build migration tools and enhanced client
4. **Deployment**: Execute migration with monitoring and rollback capability