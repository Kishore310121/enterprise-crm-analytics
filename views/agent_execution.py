"""Agent Execution: is each salesperson doing the work, and is the work converting?"""
import pandas as pd
import streamlit as st

from crm_analytics import charts, domain, metrics, ui

ctx = ui.get_context()
data = ctx.data

ui.page_header("Agent Execution",
               f"Activity and outcomes per salesperson · {data.start:%d %b %Y} – {data.end:%d %b %Y}")

if data.reps.empty:
    ui.empty_state()
    st.stop()

card = metrics.rep_scorecard(data.reps, data.opportunities, data.activities, data.start, data.end)
team_won = card["won_value"].sum()
team_quota = card["period_quota"].sum()
on_track = int((card["quota_attainment"] >= 1).sum())

c1, c2, c3, c4 = st.columns(4)
c1.metric("Team bookings", metrics.format_inr(team_won), f"{metrics.format_pct(metrics.safe_ratio(team_won, team_quota))} "
          "of pro-rated quota", delta_color="off", delta_arrow="off")
c2.metric("Completed activities", f"{int(card['activities'].sum()):,}",
          f"{card['activities'].mean():.0f} per rep", delta_color="off", delta_arrow="off")
c3.metric("Demos delivered", f"{int(card['demos'].sum()):,}", f"{int(card['no_shows'].sum())} no-shows",
          delta_color="off", delta_arrow="off")
c4.metric("Reps at or above quota", f"{on_track} of {len(card)}")

st.divider()
left, right = st.columns([1, 1], gap="large")
with left:
    st.subheader("Quota attainment")
    st.caption("Won value against quarterly quota pro-rated to the selected period.")
    ui.chart(charts.quota_attainment_chart(card), "exec_quota")
with right:
    st.subheader("Effort vs outcome")
    st.caption("Each dot is a salesperson. Top-left converts efficiently; bottom-right is busy but not closing.")
    ui.chart(charts.rep_execution_scatter(card), "exec_scatter")

st.subheader("Scorecard")
st.dataframe(
    card.assign(won_lakhs=ui.lakhs(card["won_value"]), pipe_lakhs=ui.lakhs(card["open_pipeline"]),
                attainment_pct=(card["quota_attainment"] * 100).round(0), win_pct=(card["win_rate"] * 100).round(0))[
        ["rep_name", "business_unit", "region", "activities", "calls", "emails", "meetings", "demos", "no_shows",
         "deals_created", "pipe_lakhs", "won_deals", "lost_deals", "win_pct", "won_lakhs", "attainment_pct"]],
    hide_index=True, use_container_width=True,
    column_config={
        "rep_name": "Salesperson", "business_unit": "Unit", "region": "Region", "activities": "Activities",
        "calls": "Calls", "emails": "Emails", "meetings": "Meetings", "demos": "Demos", "no_shows": "No-shows",
        "deals_created": "New deals", "pipe_lakhs": st.column_config.NumberColumn("Open pipe (₹ L)", format="%.1f"),
        "won_deals": "Won", "lost_deals": "Lost",
        "win_pct": st.column_config.NumberColumn("Win rate", format="%d%%"),
        "won_lakhs": st.column_config.NumberColumn("Won (₹ L)", format="%.1f"),
        "attainment_pct": st.column_config.ProgressColumn("Quota", format="%d%%", min_value=0, max_value=150),
    },
)
ui.download_button(card, "agent_scorecard.csv")

st.subheader("Salesperson drill-down")
rep_names = dict(zip(card["rep_id"], card["rep_name"]))
rep_id = st.selectbox("Salesperson", list(rep_names), format_func=rep_names.get, key="exec_rep")
row = card.set_index("rep_id").loc[rep_id]
rep_opps = data.opportunities[data.opportunities["owner_rep_id"] == rep_id]
rep_acts = data.activities[data.activities["rep_id"] == rep_id]

d1, d2, d3, d4 = st.columns(4)
d1.metric("Open pipeline", metrics.format_inr(row["open_pipeline"]))
d2.metric("Won in period", metrics.format_inr(row["won_value"]), f"{int(row['won_deals'])} deals", delta_color="off", delta_arrow="off")
d3.metric("Win rate", "-" if pd.isna(row["win_rate"]) else f"{row['win_rate']:.0%}")
d4.metric("Quota attainment", f"{row['quota_attainment']:.0%}")

t1, t2 = st.columns([3, 2], gap="large")
with t1:
    st.markdown("**Weekly activity**")
    ui.chart(charts.activity_trend_chart(metrics.activity_trend(rep_acts, data.start, data.end), height=280),
             "exec_rep_trend")
with t2:
    st.markdown("**Open deals**")
    open_deals = metrics.open_opportunities(rep_opps).sort_values("amount", ascending=False)
    if open_deals.empty:
        st.info("No open deals.")
    else:
        st.dataframe(
            open_deals.assign(amount_lakhs=ui.lakhs(open_deals["amount"]))[
                ["opportunity_name", "stage", "amount_lakhs", "expected_close_date"]],
            hide_index=True, use_container_width=True, height=280,
            column_config={
                "opportunity_name": "Opportunity", "stage": "Stage",
                "amount_lakhs": st.column_config.NumberColumn("₹ L", format="%.1f"),
                "expected_close_date": st.column_config.DateColumn("Close", format="DD MMM"),
            },
        )
