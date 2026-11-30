-- Example analytical queries against data/crm.db (SQLite).
-- Open with: sqlite3 data/crm.db   or any SQLite browser.

-- 1. Open pipeline by stage (snapshot)
SELECT stage,
       COUNT(*)                          AS deals,
       ROUND(SUM(amount) / 1e5, 1)       AS value_lakhs,
       ROUND(SUM(amount * probability / 100.0) / 1e5, 1) AS weighted_lakhs
FROM opportunities
WHERE stage NOT IN ('Closed Won', 'Closed Lost')
GROUP BY stage
ORDER BY MIN(probability);

-- 2. Win rate by business unit for deals closed in Q4 2026 (period)
SELECT business_unit,
       SUM(stage = 'Closed Won')  AS won,
       SUM(stage = 'Closed Lost') AS lost,
       ROUND(100.0 * SUM(stage = 'Closed Won') / COUNT(*), 1) AS win_rate_pct
FROM opportunities
WHERE closed_date BETWEEN '2026-10-01' AND '2026-12-31'
GROUP BY business_unit
ORDER BY win_rate_pct DESC;

-- 3. Open deals with no completed activity in the last 14 days
SELECT o.opportunity_id, a.account_name, o.stage, o.amount,
       MAX(act.activity_datetime) AS last_activity
FROM opportunities o
JOIN accounts a ON a.account_id = o.account_id
LEFT JOIN activities act
       ON act.opportunity_id = o.opportunity_id AND act.status = 'Completed'
WHERE o.stage NOT IN ('Closed Won', 'Closed Lost')
GROUP BY o.opportunity_id
HAVING last_activity IS NULL OR last_activity < DATE('2026-12-01', '-14 days')
ORDER BY o.amount DESC;

-- 4. Rep leaderboard: activities vs bookings, last 90 days
WITH acts AS (
    SELECT rep_id, COUNT(*) AS completed
    FROM activities
    WHERE status = 'Completed' AND activity_datetime >= DATE('2026-12-01', '-90 days')
    GROUP BY rep_id
), won AS (
    SELECT owner_rep_id AS rep_id, SUM(amount) AS won_value
    FROM opportunities
    WHERE stage = 'Closed Won' AND closed_date >= DATE('2026-12-01', '-90 days')
    GROUP BY owner_rep_id
)
SELECT r.rep_name, r.business_unit,
       COALESCE(acts.completed, 0)                    AS activities,
       ROUND(COALESCE(won.won_value, 0) / 1e5, 1)     AS won_lakhs
FROM sales_reps r
LEFT JOIN acts ON acts.rep_id = r.rep_id
LEFT JOIN won  ON won.rep_id  = r.rep_id
ORDER BY won_lakhs DESC;
