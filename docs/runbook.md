# Fantasy Football Projection System - Operations Runbook

## Overview

This runbook provides operational procedures for maintaining the Fantasy Football Projection System. It covers weekly operations, backfill procedures, troubleshooting, monitoring, and incident response.

**System Components**:
- Dagster orchestration pipeline
- PostgreSQL database
- Redis cache
- External data APIs
- Web API service

**Key Personnel**:
- On-call Engineer: monitors alerts and handles incidents
- Data Engineer: manages pipeline health and data quality
- Platform Engineer: handles infrastructure and scaling

---

## Table of Contents

- [Weekly Operations](#weekly-operations)
- [Backfill Procedures](#backfill-procedures)
- [Monitoring and Alerts](#monitoring-and-alerts)
- [Troubleshooting](#troubleshooting)
- [Incident Response](#incident-response)
- [Maintenance Procedures](#maintenance-procedures)
- [Data Quality](#data-quality)
- [Performance Optimization](#performance-optimization)
- [Emergency Procedures](#emergency-procedures)

---

## Weekly Operations

### Pre-Week Setup (Monday)

**Time**: Every Monday, 8:00 AM EST
**Duration**: ~15 minutes
**Owner**: Data Engineer

#### Tasks:

1. **Verify Current Week Configuration**
   ```bash
   # Check current NFL week
   dagster-cli asset materialize --select current_week_check

   # Verify partition configuration
   dagster-cli partition list --job weekly_projections_job
   ```

2. **Review Data Source Health**
   ```bash
   # Check external API status
   curl -H "Authorization: Bearer $API_TOKEN" https://external-api.com/health

   # Verify database connections
   dagster-cli resource test database
   ```

3. **Clear Outdated Cache**
   ```bash
   # Clear old projection cache
   redis-cli --pattern "projection:2024:W*" DEL

   # Verify cache health
   dagster-cli resource test cache
   ```

4. **Pre-populate Reference Data**
   ```bash
   # Update team rosters and injury reports
   dagster-cli job execute data_ingestion_job --config weekly_prep.yaml
   ```

### Weekly Projection Generation (Tuesday)

**Time**: Every Tuesday, 6:00 AM EST (automated)
**Duration**: ~2 hours
**Owner**: Automated (monitored by On-call Engineer)

#### Automated Process:

1. **Schedule Trigger**: `weekly_projections_schedule` runs automatically
2. **Data Ingestion**: Pulls latest stats, injuries, weather data
3. **Feature Engineering**: Calculates player metrics and trends
4. **Projection Generation**: Creates base and uncertainty projections
5. **Waiver Analysis**: Identifies breakout candidates
6. **View Materialization**: Updates UI-facing views

#### Manual Monitoring Checklist:

- [ ] Pipeline started on time (6:00 AM ± 5 minutes)
- [ ] Data ingestion completed without errors
- [ ] Projection count matches expected players (~1,200-1,500)
- [ ] Uncertainty metrics pass monotonicity checks
- [ ] Waiver recommendations generated for all active leagues
- [ ] API endpoints return fresh data

#### If Issues Occur:

```bash
# Check pipeline status
dagster-cli run list --job weekly_projections_job --limit 5

# Retry specific asset if needed
dagster-cli asset materialize --select base_projections

# Check logs for specific run
dagster-cli run logs <RUN_ID>
```

### Post-Game Updates (Sunday Evening)

**Time**: Every Sunday, 8:00 PM EST
**Duration**: ~30 minutes
**Owner**: On-call Engineer

#### Tasks:

1. **Ingest Game Results**
   ```bash
   # Trigger post-game data collection
   dagster-cli job execute --job data_ingestion_job \
     --config '{"season": 2024, "week": 5, "post_game": true}'
   ```

2. **Update Projections for Next Week**
   ```bash
   # Optional: trigger immediate update for next week
   dagster-cli job execute --job weekly_projections_job \
     --partition-key "2024_W06"
   ```

3. **Verify Accuracy Tracking**
   ```bash
   # Check that actual results were recorded
   dagster-cli asset materialize --select accuracy_metrics
   ```

---

## Backfill Procedures

### Historical Data Backfill

**When**: Season start, data corrections, model updates
**Duration**: 2-8 hours depending on scope
**Owner**: Data Engineer

#### Single Week Backfill

```bash
# Backfill specific week
dagster-cli job execute historical_backfill_job \
  --config '{
    "start_season": 2024,
    "end_season": 2024,
    "start_week": 3,
    "end_week": 3,
    "batch_size": 1,
    "league_ids": [12345]
  }'

# Monitor progress
dagster-cli run logs <RUN_ID> --follow
```

#### Multi-Week Backfill

```bash
# Backfill range of weeks (use smaller batch sizes for stability)
dagster-cli job execute historical_backfill_job \
  --config '{
    "start_season": 2024,
    "end_season": 2024,
    "start_week": 1,
    "end_week": 10,
    "batch_size": 3,
    "league_ids": [12345, 67890]
  }'
```

#### Full Season Backfill

**⚠️ WARNING**: Run during off-hours, high resource usage

```bash
# Full season backfill (run in tmux/screen session)
tmux new-session -d -s backfill_2024

# Inside tmux session:
dagster-cli job execute historical_backfill_job \
  --config '{
    "start_season": 2024,
    "end_season": 2024,
    "start_week": 1,
    "end_week": 18,
    "batch_size": 5
  }'

# Monitor with:
tmux attach -t backfill_2024
```

#### Validation Post-Backfill

```bash
# Verify data completeness
dagster-cli asset materialize --select data_quality_check

# Check projection counts by week
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
  SELECT season, week, COUNT(*) as projection_count
  FROM projections
  WHERE season = 2024
  GROUP BY season, week
  ORDER BY week;"

# Verify uncertainty monotonicity
dagster-cli asset materialize --select uncertainty_validation
```

---

## Monitoring and Alerts

### Key Metrics to Monitor

#### Pipeline Health
- **Daily projection runs**: Should complete by 8:00 AM EST
- **Data ingestion success rate**: > 99%
- **Projection generation time**: < 2 hours
- **Cache hit rate**: > 80%

#### Data Quality
- **Projection coverage**: > 95% of active players
- **Uncertainty monotonicity**: 100% (p10 ≤ p25 ≤ p50 ≤ p75 ≤ p90)
- **Statistical outliers**: < 1% of projections
- **Missing data rate**: < 2%

#### System Performance
- **API response time**: < 500ms (95th percentile)
- **Database connection pool**: < 80% utilization
- **Redis memory usage**: < 2GB
- **Disk space**: > 20% free

### Alert Configuration

#### Critical Alerts (Page On-call)

```yaml
# dagster-alerts.yaml
alerts:
  - name: "Weekly Projection Failed"
    condition: "job_failed AND job_name='weekly_projections_job'"
    severity: "critical"
    action: "page"

  - name: "Data Ingestion Down"
    condition: "consecutive_failures > 3 AND job_name='data_ingestion_job'"
    severity: "critical"
    action: "page"

  - name: "API Service Down"
    condition: "api_health_check_failures > 2"
    severity: "critical"
    action: "page"
```

#### Warning Alerts (Slack/Email)

```yaml
  - name: "High API Latency"
    condition: "api_p95_latency > 1000ms"
    severity: "warning"
    action: "slack"

  - name: "Low Cache Hit Rate"
    condition: "cache_hit_rate < 70%"
    severity: "warning"
    action: "email"

  - name: "Data Quality Issues"
    condition: "projection_coverage < 90%"
    severity: "warning"
    action: "slack"
```

### Dashboard Links

- **Pipeline Health**: `https://dagster.ffball2025.com`
- **System Metrics**: `https://grafana.ffball2025.com/d/system-overview`
- **API Metrics**: `https://grafana.ffball2025.com/d/api-performance`
- **Data Quality**: `https://grafana.ffball2025.com/d/data-quality`

---

## Troubleshooting

### Common Issues

#### 1. Weekly Projection Job Fails

**Symptoms**:
- Job shows "FAILED" status in Dagster UI
- Missing projections for current week
- API returns stale data

**Diagnosis Steps**:
```bash
# Check recent run status
dagster-cli run list --job weekly_projections_job --limit 5

# Get failure details
dagster-cli run logs <FAILED_RUN_ID>

# Check asset materialization status
dagster-cli asset list --job weekly_projections_job
```

**Common Causes & Solutions**:

- **External API timeout**:
  ```bash
  # Check API health
  curl -I https://external-api.com/health
  # Retry with longer timeout
  dagster-cli asset rematerialize --select raw_player_data
  ```

- **Database connection issue**:
  ```bash
  # Test database connection
  psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "SELECT 1;"
  # Check connection pool
  dagster-cli resource test database
  ```

- **Memory/resource exhaustion**:
  ```bash
  # Check system resources
  htop
  df -h
  # Restart with smaller batch size
  dagster-cli job execute --job weekly_projections_job --config small_batch.yaml
  ```

#### 2. Data Quality Issues

**Symptoms**:
- Unusual projection values (too high/low)
- Missing players from projections
- Uncertainty monotonicity violations

**Diagnosis**:
```bash
# Run data quality checks
dagster-cli asset materialize --select data_quality_validation

# Check for statistical outliers
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
  SELECT player_id, fantasy_points
  FROM projections
  WHERE season = 2024 AND week = 5
    AND fantasy_points > 50
  ORDER BY fantasy_points DESC;"

# Verify uncertainty metrics
dagster-cli asset materialize --select uncertainty_validation
```

**Solutions**:
- **Bad input data**: Re-run ingestion with fresh data
- **Model artifacts**: Clear model cache and retrain
- **Configuration issues**: Review scoring rules and parameters

#### 3. API Performance Issues

**Symptoms**:
- Slow response times (> 1s)
- Timeout errors
- High error rates

**Diagnosis**:
```bash
# Check API health
curl -w "%{time_total}" https://api.ffball2025.com/v1/health

# Monitor database queries
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
  SELECT query, calls, total_time, mean_time
  FROM pg_stat_statements
  ORDER BY total_time DESC
  LIMIT 10;"

# Check Redis performance
redis-cli --latency-history -i 1
```

**Solutions**:
- **Database bottleneck**: Add indexes, optimize queries
- **Cache issues**: Clear and warm cache, check Redis memory
- **Load balancing**: Scale API instances

#### 4. Cache Problems

**Symptoms**:
- Stale data in API responses
- Low cache hit rates
- Redis connection errors

**Diagnosis**:
```bash
# Check Redis status
redis-cli ping
redis-cli info memory

# Check cache hit rates
redis-cli info stats | grep hit_rate

# List cached keys
redis-cli keys "projection:*" | head -20
```

**Solutions**:
```bash
# Clear stale cache
redis-cli flushall

# Restart Redis service
sudo systemctl restart redis

# Warm cache with fresh data
dagster-cli asset materialize --select materialized_views
```

---

## Incident Response

### Severity Levels

#### S1 - Critical (Page immediately)
- **Definition**: Complete service outage or data corruption
- **Response Time**: 15 minutes
- **Examples**: API down, weekly projections missing, database corruption

#### S2 - High (Slack alert)
- **Definition**: Partial functionality impaired
- **Response Time**: 1 hour
- **Examples**: Some projections missing, high API latency

#### S3 - Medium (Email alert)
- **Definition**: Minor functionality issues
- **Response Time**: 4 hours
- **Examples**: Cache hit rate low, non-critical job failures

### Incident Response Procedure

#### 1. Initial Response (0-15 minutes)

- **Acknowledge alert** in PagerDuty/Slack
- **Assess impact**: How many users/leagues affected?
- **Check system status**: `https://status.ffball2025.com`
- **Triage**: Determine severity level

#### 2. Investigation (15-30 minutes)

```bash
# Quick health checks
curl -I https://api.ffball2025.com/v1/health
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "SELECT 1;"
redis-cli ping

# Check recent pipeline runs
dagster-cli run list --limit 10

# Review error logs
tail -n 100 /var/log/ffball2025/api.log
journalctl -u dagster-daemon --since "1 hour ago"
```

#### 3. Mitigation (30-60 minutes)

- **Immediate fixes**: Restart services, clear cache, retry jobs
- **Workarounds**: Serve cached data, disable problematic features
- **Communication**: Update status page, notify stakeholders

#### 4. Resolution and Follow-up

- **Root cause analysis**: Document findings
- **Permanent fixes**: Code changes, configuration updates
- **Post-mortem**: Schedule within 48 hours of resolution

### Communication Templates

#### Status Page Update
```
🔴 INVESTIGATING: We're currently investigating an issue with projection data updates. New projections may be delayed. We'll provide updates every 15 minutes.

🟡 UPDATE: Issue identified with external data source. Implementing workaround. ETA for full resolution: 2:00 PM EST.

🟢 RESOLVED: All systems operational. Projection data has been updated with latest information.
```

#### Slack Incident Alert
```
🚨 INCIDENT ALERT 🚨
Severity: S1 - Critical
Issue: Weekly projections failed to generate
Impact: No fresh projections available for Week 5
Response: @oncall investigating
Status: https://status.ffball2025.com
```

---

## Maintenance Procedures

### Scheduled Maintenance

#### Monthly Database Maintenance

**Time**: First Saturday of month, 2:00 AM EST
**Duration**: 1-2 hours
**Owner**: Platform Engineer

```bash
# 1. Create maintenance mode
curl -X POST https://api.ffball2025.com/admin/maintenance-mode

# 2. Database vacuum and analyze
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "VACUUM ANALYZE;"

# 3. Update statistics
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "ANALYZE;"

# 4. Reindex frequently used tables
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "REINDEX TABLE projections;"

# 5. Clear old partition data (keep 2 seasons)
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
  DELETE FROM projections
  WHERE season < 2023;"

# 6. Exit maintenance mode
curl -X DELETE https://api.ffball2025.com/admin/maintenance-mode
```

#### Weekly Cache Cleanup

**Time**: Every Sunday, 3:00 AM EST
**Duration**: 10 minutes
**Owner**: Automated

```bash
# Clear expired projection cache
redis-cli --eval cleanup_expired_cache.lua

# Optimize Redis memory
redis-cli config set save "900 1"
redis-cli bgsave
```

### Deployment Procedures

#### Code Deployment

```bash
# 1. Run tests
pytest tests/ -v

# 2. Deploy to staging
git push origin staging
./deploy.sh staging

# 3. Run smoke tests
./smoke_tests.sh staging

# 4. Deploy to production
git push origin main
./deploy.sh production

# 5. Verify deployment
curl https://api.ffball2025.com/v1/health
dagster-cli asset list --job weekly_projections_job
```

#### Database Schema Changes

```bash
# 1. Create migration
alembic revision --autogenerate -m "Add new projection fields"

# 2. Test migration on staging
alembic upgrade head

# 3. Backup production database
pg_dump -h $PROD_DB_HOST -U $DB_USER $DB_NAME > backup_$(date +%Y%m%d).sql

# 4. Apply to production during maintenance window
alembic upgrade head

# 5. Verify schema changes
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "\d projections"
```

---

## Data Quality

### Daily Data Quality Checks

**Time**: 9:00 AM EST daily (after projections complete)
**Owner**: Automated (reviewed by Data Engineer)

#### Automated Checks

```yaml
# data_quality_checks.yaml
checks:
  - name: "projection_coverage"
    query: "SELECT COUNT(*) FROM projections WHERE season = 2024 AND week = CURRENT_WEEK"
    threshold: "> 1200"

  - name: "uncertainty_monotonicity"
    query: "SELECT COUNT(*) FROM projections WHERE p10 > p25 OR p25 > p50 OR p50 > p75 OR p75 > p90"
    threshold: "= 0"

  - name: "statistical_outliers"
    query: "SELECT COUNT(*) FROM projections WHERE fantasy_points > 50 OR fantasy_points < 0"
    threshold: "< 10"

  - name: "missing_recent_stats"
    query: "SELECT COUNT(*) FROM players p LEFT JOIN weekly_stats ws ON p.id = ws.player_id WHERE p.active = true AND ws.week IS NULL"
    threshold: "< 50"
```

#### Manual Review Process

```bash
# Weekly data quality review (Wednesdays)

# 1. Check projection distributions
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
  SELECT position,
         COUNT(*) as count,
         AVG(fantasy_points) as avg_points,
         STDDEV(fantasy_points) as stddev_points
  FROM projections p
  JOIN players pl ON p.player_id = pl.id
  WHERE p.season = 2024 AND p.week = 5
  GROUP BY position;"

# 2. Review accuracy trends
dagster-cli asset materialize --select accuracy_trend_analysis

# 3. Check for data anomalies
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
  SELECT pl.name, p.fantasy_points, p.p10, p.p90
  FROM projections p
  JOIN players pl ON p.player_id = pl.id
  WHERE p.season = 2024 AND p.week = 5
    AND (p.fantasy_points > 40 OR p.p90 - p.p10 > p.fantasy_points * 2)
  ORDER BY p.fantasy_points DESC;"
```

### Data Quality Incident Response

#### When Checks Fail

1. **Assess Impact**: How many projections affected?
2. **Identify Root Cause**: Data source, model, or pipeline issue?
3. **Immediate Action**: Revert to previous good data if severe
4. **Fix and Rerun**: Correct issue and regenerate projections
5. **Validate**: Confirm data quality checks pass

#### Data Correction Procedures

```bash
# If bad data detected after publication

# 1. Stop serving bad data
curl -X POST https://api.ffball2025.com/admin/cache/disable

# 2. Fix source issue and rerun
dagster-cli asset rematerialize --select-group projections

# 3. Validate corrections
dagster-cli asset materialize --select data_quality_validation

# 4. Re-enable cache with fresh data
curl -X POST https://api.ffball2025.com/admin/cache/enable
```

---

## Performance Optimization

### Database Performance

#### Query Optimization

```sql
-- Key indexes for performance
CREATE INDEX CONCURRENTLY idx_projections_lookup
ON projections (season, week, league_id, player_id);

CREATE INDEX CONCURRENTLY idx_projections_position
ON projections (season, week)
INCLUDE (player_id, fantasy_points, p10, p90);

CREATE INDEX CONCURRENTLY idx_weekly_stats_lookup
ON weekly_stats (player_id, season, week);
```

#### Connection Pool Tuning

```ini
# postgresql.conf
max_connections = 200
shared_buffers = 2GB
effective_cache_size = 6GB
work_mem = 16MB
maintenance_work_mem = 512MB

# Dagster resource config
database:
  pool_size: 20
  max_overflow: 40
  pool_timeout: 60
  pool_recycle: 1800
```

### Cache Optimization

#### Redis Configuration

```ini
# redis.conf
maxmemory 4GB
maxmemory-policy allkeys-lru
save 900 1
tcp-keepalive 300
```

#### Cache Strategy

```python
# Cache keys and TTL strategy
CACHE_KEYS = {
    "projection:{season}:{week}:{league_id}": 3600,  # 1 hour
    "waiver:{season}:{week}:{league_id}": 1800,      # 30 minutes
    "rankings:{season}:{week}:{position}": 7200,     # 2 hours
    "player:{player_id}:stats": 86400,               # 24 hours
}
```

### API Performance

#### Response Time Optimization

```bash
# Monitor slow queries
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
  SELECT query, calls, total_time, mean_time, rows
  FROM pg_stat_statements
  WHERE mean_time > 100
  ORDER BY total_time DESC
  LIMIT 20;"

# Check API endpoint performance
curl -w "@curl-format.txt" -s -o /dev/null https://api.ffball2025.com/v1/projections
```

#### Load Testing

```bash
# Weekly load test (during off-peak hours)
artillery run load-test-config.yml

# Monitor during load test
watch 'curl -w "%{time_total}" https://api.ffball2025.com/v1/health'
```

---

## Emergency Procedures

### Complete System Failure

#### Recovery Checklist

1. **Assess Scope**: All services down or partial?
2. **Check Infrastructure**: AWS/servers, database, network
3. **Restore from Backup**: Latest good state
4. **Validate Restoration**: Run health checks
5. **Communicate**: Status page, stakeholders

#### Database Recovery

```bash
# If database corruption detected

# 1. Stop all services
sudo systemctl stop dagster-daemon
sudo systemctl stop api-service

# 2. Restore from latest backup
pg_restore -h $DB_HOST -U $DB_USER -d $DB_NAME backup_latest.sql

# 3. Verify data integrity
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "SELECT COUNT(*) FROM projections WHERE season = 2024;"

# 4. Restart services
sudo systemctl start dagster-daemon
sudo systemctl start api-service

# 5. Run health checks
curl https://api.ffball2025.com/v1/health
```

### Data Loss Recovery

#### If Recent Data Lost

```bash
# Determine scope of loss
psql -h $DB_HOST -U $DB_USER -d $DB_NAME -c "
  SELECT MAX(week) as latest_week
  FROM projections
  WHERE season = 2024;"

# Restore missing weeks from backups or re-run pipeline
dagster-cli job execute historical_backfill_job \
  --config '{
    "start_season": 2024,
    "end_season": 2024,
    "start_week": 4,
    "end_week": 5
  }'
```

### External API Failure

#### When Primary Data Source Down

```bash
# Check status
curl -I https://external-api.com/health

# Switch to backup data source
dagster-cli job execute data_ingestion_job \
  --config backup_source_config.yaml

# Or serve cached data
curl -X POST https://api.ffball2025.com/admin/serve-cached-only
```

---

## Contact Information

### Emergency Contacts

- **On-call Engineer**: +1-555-0123 (PagerDuty)
- **Data Engineering Lead**: data-eng@ffball2025.com
- **Platform Engineering Lead**: platform@ffball2025.com
- **Engineering Manager**: eng-manager@ffball2025.com

### Escalation Path

1. **On-call Engineer** (0-30 minutes)
2. **Data Engineering Lead** (30-60 minutes)
3. **Engineering Manager** (1+ hours)
4. **CTO** (Critical incidents affecting all customers)

### External Contacts

- **AWS Support**: Case portal + phone for P1 issues
- **External API Provider**: support@external-api.com
- **Database Consulting**: dba-support@consulting.com

---

## Change Log

| Date | Version | Changes | Author |
|------|---------|---------|--------|
| 2024-09-16 | 1.0 | Initial runbook creation | Data Engineering |
| 2024-09-20 | 1.1 | Added backfill procedures | Platform Engineering |
| 2024-10-01 | 1.2 | Updated monitoring thresholds | On-call Engineering |

---

**Last Updated**: September 16, 2024
**Next Review**: December 16, 2024
**Document Owner**: Data Engineering Team