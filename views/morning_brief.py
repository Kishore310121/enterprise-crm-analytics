"""Morning Brief: what a sales manager needs to know before the day starts."""
import pandas as pd
import streamlit as st

from crm_analytics import charts, metrics, ui

ctx = ui.get_context()
data = ctx.data
as_of = data.as_of
end_of_today = as_of + pd.Timedelta(hours=23, minutes=59, seconds=59)

ui.page_header("Morning Brief", f"{as_of:%A, %d %B %Y} · open pipeline, today's demos and deals that need attention")

if data.is_empty:
    ui.empty_state()
    st.stop()

kpis = metrics.pipeline_kpis(data.opportunities, data.start, data.end)
today_demos = metrics.demos_between(data.activities, data.opportunities, data.reps, data.accounts, as_of, end_of_today)
attention = metrics.attention_items(data.opportunities, data.activities, as_of,
                                    ctx.settings.stale_days, ctx.settings.closing_soon_days)
active_accounts = data.opportunities.loc[
    data.opportunities["stage"].isin(metrics.domain.OPEN_STAGES), "account_id"].nunique()

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Open pipeline", metrics.format_inr(kpis.open_value), f"{kpis.open_count} deals", delta_color="off", delta_arrow="off")
c2.metric("Weighted pipeline", metrics.format_inr(kpis.weighted_value), "by stage probability", delta_color="off", delta_arrow="off")
c3.metric("Accounts with open deals", f"{active_accounts:,}")
c4.metric("Demos today", f"{len(today_demos)}")
c5.metric("Deals needing attention", f"{len(attention)}", metrics.format_inr(attention["amount"].sum())
          + " at stake", delta_color="off", delta_arrow="off")

st.divider()
left, right = st.columns([3, 2], gap="large")

with left:
    st.subheader("Today's demos")
    if today_demos.empty:
        st.info("No demos on the calendar today.", icon=":material/event_available:")
    else:
        view = today_demos.assign(time=today_demos["activity_datetime"].dt.strftime("%H:%M"),
                                  amount_lakhs=ui.lakhs(today_demos["amount"]))
        st.dataframe(
            view[["time", "account_name", "city", "stage", "amount_lakhs", "rep_name", "status"]],
            hide_index=True, use_container_width=True,
            column_config={
                "time": "Time", "account_name": "Account", "city": "City", "stage": "Stage",
                "amount_lakhs": st.column_config.NumberColumn("Deal (₹ L)", format="%.1f"),
                "rep_name": "Salesperson", "status": "Status",
            },
        )

with right:
    st.subheader("Demos this week")
    week_demos = metrics.demos_between(data.activities, data.opportunities, data.reps, data.accounts,
                                       as_of, as_of + pd.Timedelta(days=7))
    ui.chart(charts.demos_by_day_chart(week_demos, as_of), "brief_demos_week")

st.subheader("Needs attention")
st.caption(f"Open deals past their expected close date, with no completed activity in "
           f"{ctx.settings.stale_days}+ days, or in Proposal/Negotiation and closing within "
           f"{ctx.settings.closing_soon_days} days. Largest deals first.")
if attention.empty:
    st.success("Nothing needs attention - every open deal is active and on schedule.", icon=":material/check_circle:")
else:
    names = data.accounts.set_index("account_id")["account_name"]
    reps = data.reps.set_index("rep_id")["rep_name"]
    view = attention.assign(
        account=attention["account_id"].map(names),
        salesperson=attention["owner_rep_id"].map(reps),
        amount_lakhs=ui.lakhs(attention["amount"]),
    )
    st.dataframe(
        view[["opportunity_id", "account", "stage", "amount_lakhs", "expected_close_date",
              "days_since_activity", "salesperson", "reasons"]],
        hide_index=True, use_container_width=True, height=380,
        column_config={
            "opportunity_id": "Opportunity", "account": "Account", "stage": "Stage",
            "amount_lakhs": st.column_config.NumberColumn("Amount (₹ L)", format="%.1f"),
            "expected_close_date": st.column_config.DateColumn("Expected close", format="DD MMM YYYY"),
            "days_since_activity": st.column_config.NumberColumn("Days since activity", format="%d"),
            "salesperson": "Owner", "reasons": st.column_config.TextColumn("Why it's flagged", width="large"),
        },
    )
    ui.download_button(view.drop(columns=["amount_lakhs"]), f"attention_{as_of:%Y%m%d}.csv")

st.subheader("Open pipeline by stage")
ui.chart(charts.stage_funnel_chart(metrics.stage_funnel(data.opportunities)), "brief_funnel")
