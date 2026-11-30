# Metric definitions

Every metric is implemented in [`crm_analytics/metrics.py`](../crm_analytics/metrics.py) and
covered by tests in [`tests/test_metrics.py`](../tests/test_metrics.py).

**Snapshot vs period.** *Snapshot* metrics describe the pipeline as of the data date and ignore
the period filter. *Period* metrics count events (deals created or closed, activities)
inside the selected date range. Region, business-unit and salesperson filters apply to both.

| Metric | Type | Definition |
|---|---|---|
| Open pipeline | Snapshot | Sum of `amount` for opportunities in an open stage (Prospecting → Negotiation) |
| Weighted pipeline | Snapshot | Σ `amount × stage probability` over open opportunities |
| New pipeline | Period | Sum of `amount` for opportunities **created** in the period |
| Won value / deals | Period | Opportunities in *Closed Won* with `closed_date` in the period |
| Win rate | Period | won ÷ (won + lost), counting deals closed in the period; blank if none closed |
| Avg won deal | Period | Mean `amount` of deals won in the period |
| Avg sales cycle | Period | Mean days from `created_date` to `closed_date` for deals won in the period |
| Bookings by month | Period | Won value per calendar month; months with no wins show as zero |
| Completed activities | Period | Activities with status *Completed* in the period |
| No-show rate | Period | No-shows ÷ (completed + no-show) meetings and demos |
| Period quota | Period | `quarterly_quota × days in period ÷ 91` |
| Quota attainment | Period | Won value ÷ period quota |
| Last activity | Snapshot | Latest **completed** activity before the data date; scheduled items don't count |
| Next activity | Snapshot | Earliest **scheduled** activity on or after the data date |

## "Needs attention" rules

An open opportunity is flagged when **any** of these hold. Every reason that applies is listed.

| Reason | Rule | Setting |
|---|---|---|
| Past expected close date | `expected_close_date` < data date | - |
| No activity in N+ days | days since last completed activity (or since creation if none) > N | `STALE_OPPORTUNITY_DAYS` (14) |
| Closing within N days | stage is Proposal or Negotiation and expected close is within N days | `CLOSING_SOON_DAYS` (7) |

Flagged deals are sorted by amount, so the most money at risk comes first.

## Stage probabilities

| Stage | Probability |
|---|---|
| Prospecting | 10% |
| Qualification | 20% |
| Demo Scheduled | 40% |
| Proposal | 60% |
| Negotiation | 80% |
| Closed Won | 100% |
| Closed Lost | 0% |
