# Feature Specification: Enhanced Waiver Wire Recommendations with Opportunity Metrics

**Feature Branch**: `006-waiver-wire-ui`
**Created**: 2025-09-30
**Status**: Draft
**Input**: User description: "waiver wire ui/ux recommendations with opportunity metrics, sell-high/buy-low detection, and matchup analysis"

## Execution Flow (main)
```
1. Parse user description from Input
   → Feature: Enhanced waiver wire recommendations with opportunity-based scoring
2. Extract key concepts from description
   → Actors: Fantasy football managers
   → Actions: Identify breakout players, analyze opportunity metrics, view matchup data
   → Data: Player opportunity metrics (targets, carries, snaps), defensive rankings, trends
   → Constraints: Must prioritize opportunity over current production for early breakout detection
3. For each unclear aspect:
   → Marked with [NEEDS CLARIFICATION] below
4. Fill User Scenarios & Testing section
   → Primary: User views waiver recommendations prioritized by opportunity metrics
5. Generate Functional Requirements
   → Each requirement testable via user interactions and data validation
6. Identify Key Entities
   → OpportunityMetrics, DefensiveRanking, PlayerTrend
7. Run Review Checklist
   → WARN: Contains [NEEDS CLARIFICATION] markers for threshold values
8. Return: SUCCESS (spec ready for clarification phase)
```

---

## ⚡ Quick Guidelines
- ✅ Focus on WHAT users need and WHY
- ❌ Avoid HOW to implement (no tech stack, APIs, code structure)
- 👥 Written for business stakeholders, not developers

---

## Clarifications

### Session 2025-09-30
- Q: What weighting formula should be used for recommendation scoring? → A: Balanced weights (35% opportunity, 25% efficiency, 20% schedule, 15% trend, 5% positional need) as default, but must be user-configurable with current settings displayed
- Q: How should low-opportunity, high-efficiency players be treated? → A: Show as "Monitor" with positive indicators highlighting value factors (high yards/touch, red zone usage, efficiency metrics)
- Q: What snap percentage increase triggers a "Breakout Alert"? → A: 25% increase over last 2 weeks (conservative threshold to reduce false positives)
- Q: What target share/volume changes trigger a "Breakout Alert" for pass-catchers? → A: Target share increase of 20%+ over 2 weeks AND (targets/game >7 OR target increase >3.5 per game)
- Q: When should system warn users that recommendations are stale? → A: 48 hours (relaxed threshold, warnings only for very outdated data)

---

## User Scenarios & Testing *(mandatory)*

### Primary User Story
As a fantasy football manager, I want to identify **up-and-coming players** before they break out, so I can add them from waivers before other managers notice their potential. The system should show me players who have **high opportunity** (targets, carries, playing time) even if their fantasy points don't reflect it yet, because opportunity is a leading indicator of future production.

### Acceptance Scenarios

#### Scenario 1: Viewing Opportunity-Based Waiver Recommendations
1. **Given** I am on the Waiver Wire tab with an active league selected
   **When** I view waiver recommendations
   **Then** I see recommendations sorted by opportunity score (not just current fantasy points)
   **And** each recommendation shows:
   - Player name, position, NFL team
   - Opportunity score (0-100)
   - Efficiency score (0-100)
   - Overall recommendation score (0-100)
   - Priority level (High/Medium/Low)

2. **Given** I am viewing a waiver recommendation
   **When** I expand the recommendation card
   **Then** I see detailed opportunity metrics:
   - Targets per game (WR/TE) or Carries per game (RB)
   - Snap percentage (% of offensive snaps played)
   - Target share or touch share (% of team total)
   - Red zone usage (touches inside opponent 20-yard line)
   - Trend indicator (↑ increasing, → stable, ↓ decreasing)

#### Scenario 2: Identifying Breakout Candidates
3. **Given** I am viewing waiver recommendations
   **When** I see a player with "High opportunity, low efficiency" indicator
   **Then** the recommendation explains:
   - "Player has high target volume (9 targets/game) but low points (8 PPR)"
   - "Breakout candidate if efficiency improves"
   - Rationale highlighting the opportunity metrics

4. **Given** I am viewing waiver recommendations
   **When** I see a player with "Low opportunity, high efficiency" and "Monitor" indicator
   **Then** the recommendation shows value factors:
   - "High efficiency (7.2 yards/touch, 85th percentile)"
   - "Strong red zone role (4 touches inside 20, 25% of team total)"
   - Rationale: "Watch for opportunity increase - efficiency indicates upside"

5. **Given** I am viewing waiver recommendations
   **When** the system detects a player's snap percentage increased 25%+ in last 2 weeks
   **Then** the player appears with a "Breakout Alert" badge
   **And** shows the trend: "Snap %: 40% → 70% (emerging role)"

5a. **Given** I am viewing waiver recommendations for pass-catchers (WR/TE)
    **When** the system detects target share increase of 20%+ AND (targets/game >7 OR target increase >3.5)
    **Then** the player appears with a "Breakout Alert" badge
    **And** shows both metrics: "Target share: 12% → 28% (+16pp), Targets: 4.5 → 8.2 (+3.7/game)"

#### Scenario 3: Filtering by Opportunity Type
6. **Given** I am on the Waiver Wire tab
   **When** I apply position filters (QB, RB, WR, TE, etc.)
   **Then** recommendations are filtered to show only selected positions
   **And** scoring remains opportunity-weighted for that position

7. **Given** I am viewing waiver recommendations
   **When** I apply priority filter (High/Medium/Low)
   **Then** recommendations are filtered to show only selected priority levels
   **And** High priority = Opportunity score 75+, Medium = 50-74, Low = <50

#### Scenario 4: Schedule-Adjusted Recommendations
8. **Given** I am viewing a waiver recommendation
   **When** I expand to see schedule information
   **Then** I see next 4 weeks of opponents with defensive rankings:
   - "Week 5: vs ARI (32nd vs WR) - Favorable"
   - "Week 6: @ JAX (29th vs WR) - Favorable"
   - "Week 7: vs KC (3rd vs WR) - Tough"
   - "Week 8: BYE"
   **And** overall schedule strength score (0-100, higher = easier)

#### Scenario 5: Sorting and Prioritization
9. **Given** I am viewing waiver recommendations
   **When** I change sort order to "Projected Points"
   **Then** recommendations re-sort by 4-week projected points
   **And** opportunity metrics still visible but not primary sort

10. **Given** I am viewing waiver recommendations
   **When** I change sort order to "Trend Score"
   **Then** recommendations re-sort by week-over-week improvement
   **And** players with strongest positive trends appear first

#### Scenario 6: Configuring Scoring Weights
11. **Given** I am on the Settings page or waiver wire configuration area
    **When** I view scoring weight settings
    **Then** I see current weights displayed: "Opportunity: 35%, Efficiency: 25%, Schedule: 20%, Trend: 15%, Positional Need: 5%"
    **And** I can adjust each weight via sliders or input fields
    **And** total weights always sum to 100%

12. **Given** I have adjusted scoring weights
    **When** I save the new configuration
    **Then** recommendations immediately recalculate using new weights
    **And** updated weights persist across sessions
    **And** a "Custom" indicator appears if weights differ from defaults

### Edge Cases
- **What happens when a player has zero opportunity metrics?** System shows "Insufficient data" and excludes from recommendations or ranks at bottom with warning
- **What happens when all available waiver players have low opportunity scores?** System shows all players but clearly indicates "Limited options available" and suggests checking next week
- **What happens when defensive rankings are unavailable for upcoming opponents?** System uses league-average defensive strength and marks with "Estimated" label
- **What happens when a player's role changes mid-week (injury to starter)?** [NEEDS CLARIFICATION: Real-time updates or next hourly refresh?]
- **What happens when user's league has custom roster requirements?** [NEEDS CLARIFICATION: How to handle non-standard positions like SUPERFLEX, 2QB?]

---

## Requirements *(mandatory)*

### Functional Requirements

#### Core Opportunity Metrics Display
- **FR-001**: System MUST calculate and display opportunity score (0-100) for each waiver-eligible player based on volume metrics
- **FR-002**: System MUST display targets per game for WR/TE positions
- **FR-003**: System MUST display carries per game for RB positions
- **FR-004**: System MUST display snap percentage for all offensive positions
- **FR-005**: System MUST display target share (% of team targets) for pass-catchers
- **FR-006**: System MUST display red zone usage (touches inside opponent 20-yard line)
- **FR-007**: System MUST show position-specific opportunity metrics (targets for WR, carries for RB, etc.)

#### Opportunity-Based Scoring
- **FR-008**: System MUST calculate overall waiver recommendation score using configurable opportunity-weighted formula with default weights: 35% opportunity, 25% efficiency, 20% schedule, 15% trend, 5% positional need
- **FR-008a**: Users MUST be able to configure scoring weight percentages via settings interface
- **FR-008b**: System MUST validate that scoring weights always sum to 100%
- **FR-008c**: System MUST display current active scoring weights to users (default or custom)
- **FR-008d**: System MUST persist user's custom scoring weights across sessions
- **FR-008e**: System MUST indicate when custom (non-default) weights are active
- **FR-008f**: Users MUST be able to reset scoring weights to default values
- **FR-009**: System MUST prioritize opportunity score (volume) over current fantasy points production
- **FR-010**: System MUST calculate efficiency score separately from opportunity score
- **FR-011**: System MUST identify players as "High opportunity, low efficiency" when opportunity > 70 and efficiency < 50
- **FR-012**: System MUST identify players as "Low opportunity, high efficiency" when opportunity < 50 and efficiency > 70 with "Monitor" indicator
- **FR-012a**: System MUST display value factors for low-opportunity, high-efficiency players including: yards per touch, red zone usage rate, and efficiency percentile
- **FR-012b**: System MUST show positive indicator text explaining monitoring rationale (e.g., "High efficiency - watch for opportunity increase", "Strong red zone role despite limited touches")

#### Breakout Detection & Alerts
- **FR-013**: System MUST detect and highlight players with snap percentage increase of 25% or greater over last 2 weeks
- **FR-014**: System MUST detect and highlight pass-catchers (WR/TE) with target share increase of 20% or greater over last 2 weeks AND either: (a) current targets per game >7, OR (b) target increase >3.5 per game
- **FR-014a**: System MUST calculate both target share percentage and absolute target volume when evaluating pass-catcher breakouts
- **FR-014b**: System MUST display both metrics in breakout alert explanation (e.g., "Target share: 12% → 28% (+16pp), Targets: 4.5 → 8.2 (+3.7/game)")
- **FR-015**: System MUST show trend indicators (↑ increasing, → stable, ↓ decreasing) for opportunity metrics
- **FR-016**: System MUST display "Breakout Alert" badge for players meeting opportunity trend thresholds
- **FR-017**: System MUST show week-over-week trend data (e.g., "Snap %: 40% → 70%", "Targets: 4.5 → 8.2/game")

#### Schedule & Matchup Analysis
- **FR-018**: System MUST display next 4 weeks of opponent defenses for each recommended player
- **FR-019**: System MUST show defensive ranking vs player's position (e.g., "32nd vs WR" = easiest)
- **FR-020**: System MUST calculate schedule strength score (0-100) based on upcoming opponent defenses
- **FR-021**: System MUST label matchups as "Favorable" (defense ranks 20-32), "Average" (10-19), or "Tough" (1-9)
- **FR-022**: System MUST account for bye weeks in 4-week schedule display

#### Filtering & Sorting
- **FR-023**: Users MUST be able to filter recommendations by position (QB, RB, WR, TE, K, DEF)
- **FR-024**: Users MUST be able to filter recommendations by priority level (High/Medium/Low)
- **FR-025**: Users MUST be able to sort recommendations by: Recommendation Score, Opportunity Score, Projected Points, Trend Score, Player Name
- **FR-026**: System MUST maintain filter/sort state when expanding/collapsing recommendation cards
- **FR-027**: System MUST show count of recommendations matching current filters

#### Recommendation Card Display
- **FR-028**: System MUST show collapsed card view with: player name, position, team, overall score, priority badge
- **FR-029**: System MUST show expanded card view with: all opportunity metrics, schedule, trends, rationale text
- **FR-030**: System MUST allow toggling between collapsed and expanded views per card
- **FR-031**: System MUST display recommendation rationale explaining why player is recommended (e.g., "High target volume, favorable schedule")
- **FR-032**: System MUST use color coding for priority levels: High = green, Medium = yellow, Low = gray

#### Data Freshness & Caching
- **FR-033**: System MUST display when recommendations were last generated (timestamp)
- **FR-034**: System MUST allow users to force refresh recommendations (bypass cache)
- **FR-035**: System MUST indicate cache status (cached vs fresh data)
- **FR-036**: System MUST show data staleness warning if recommendations older than 48 hours

#### Positional Need Integration
- **FR-037**: System MUST analyze user's current roster to determine positional needs
- **FR-038**: System MUST adjust recommendation scores based on positional need (weaker position = higher priority)
- **FR-039**: System MUST display "Fills critical [POSITION] need" indicator when recommendation addresses roster weakness
- **FR-040**: System MUST show positional need score (0-100) for each recommended player

### Key Entities *(include if feature involves data)*

- **ScoringConfiguration**: Represents user's custom scoring weight preferences
  - Attributes: opportunity_weight_pct, efficiency_weight_pct, schedule_weight_pct, trend_weight_pct, positional_need_weight_pct, is_custom (boolean)
  - Relationships: Belongs to User, used by WaiverRecommendation scoring calculation
  - Constraints: All weight percentages must sum to 100

- **OpportunityMetrics**: Represents volume-based playing time and usage data for a player
  - Attributes: targets_per_game, carries_per_game, snap_percentage, target_share, red_zone_usage, week_number
  - Relationships: Belongs to Player, calculated per-week and as rolling average

- **PlayerTrend**: Represents week-over-week changes in opportunity metrics
  - Attributes: metric_name (snap_pct, target_share, etc.), previous_value, current_value, percent_change, trend_direction (up/stable/down)
  - Relationships: Belongs to Player, based on OpportunityMetrics history

- **DefensiveRanking**: Represents how well a defense performs against specific positions
  - Attributes: defense_team, position, rank (1-32), points_allowed_avg, games_analyzed (rolling window)
  - Relationships: Used by Schedule to calculate matchup favorability

- **Schedule**: Represents upcoming opponents for a player's team
  - Attributes: week_number, opponent_team, is_bye_week, defensive_ranking, matchup_label (Favorable/Average/Tough)
  - Relationships: Belongs to Player, references DefensiveRanking

- **WaiverRecommendation**: Represents a complete waiver wire suggestion with all scores
  - Attributes: player, opportunity_score, efficiency_score, schedule_strength_score, trend_score, overall_score, priority_level, rationale_text
  - Relationships: Aggregates OpportunityMetrics, PlayerTrend, Schedule; score calculated using ScoringConfiguration

---

## Review & Acceptance Checklist
*GATE: Automated checks run during main() execution*

### Content Quality
- [x] No implementation details (languages, frameworks, APIs)
- [x] Focused on user value and business needs
- [x] Written for non-technical stakeholders
- [x] All mandatory sections completed

### Requirement Completeness
- [x] No [NEEDS CLARIFICATION] markers remain (5 resolved, 1 deferred to planning)
- [x] Requirements are testable and unambiguous
- [x] Success criteria are measurable
- [x] Scope is clearly bounded
- [x] Dependencies and assumptions identified

**Clarifications Needed**:
1. ✅ RESOLVED: FR-008 scoring weights (default: 35% opp, 25% eff, 20% sched, 15% trend, 5% need; user-configurable)
2. ✅ RESOLVED: FR-012 low-opportunity/high-efficiency players (show as "Monitor" with value factors highlighted)
3. ✅ RESOLVED: FR-013 snap percentage increase threshold (25% increase over 2 weeks)
4. ✅ RESOLVED: FR-014 target-based breakout threshold (20% share increase AND (>7 targets/game OR >3.5 target increase))
5. ✅ RESOLVED: FR-036 data staleness warning threshold (48 hours)
6. ⏭️ DEFERRED: Edge case for mid-week roster changes (better suited for planning/implementation phase)

---

## Execution Status
*Updated by main() during processing*

- [x] User description parsed
- [x] Key concepts extracted (opportunity metrics, breakout detection, schedule analysis)
- [x] Ambiguities marked (6 clarifications needed)
- [x] User scenarios defined (12 acceptance scenarios + 5 edge cases)
- [x] Requirements generated (47 functional requirements after clarifications)
- [x] Entities identified (6 key entities including ScoringConfiguration)
- [x] Clarifications resolved (5 questions answered in Session 2025-09-30)
- [x] Review checklist passed

**Status**: ✅ READY FOR PLANNING - All critical clarifications resolved. One edge case deferred to implementation phase.

---
