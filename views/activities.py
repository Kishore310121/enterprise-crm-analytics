"""Activity Tracking: volume and mix of sales activity, plus the upcoming schedule."""
import pandas as pd
import streamlit as st

from crm_analytics import charts, domain, metrics, ui

ctx = ui.get_context()
data = ctx.data
acts = data.activities

ui.page_header("Activity Tracking",
               f"Calls, emails, meetings, demos and follow-ups · {data.start:%d %b %Y} – {data.end:%d %b %Y}")

if acts.empty:
    ui.empty_state()
    st.stop()

period = metrics.activities_in_period(acts, data.start, data.end)
done = period[period["status"] == domain.ACTIVITY_COMPLETED]
meetings = period[period["activity_type"].isin(["Meeting", "Demo"]) & (period["status"] != domain.ACTIVITY_SCHEDULED)]
no_show_rate = metrics.safe_ratio((meetings["status"] == domain.ACTIVITY_NO_SHOW).sum(), len(meetings))
talk_hours = done["duration_minutes"].sum() / 60
days = max(1, (data.end.normalize() - data.start.normalize()).days + 1)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Completed activities", f"{len(done):,}", f"{len(done) / days * 7:.0f} per week", delta_color="off", delta_arrow="off")
c2.metric("Customer-facing hours", f"{talk_hours:,.0f} h", "calls, meetings and demos", delta_color="off", delta_arrow="off")
c3.metric("Meeting / demo no-show rate", metrics.format_pct(no_show_rate))
upcoming = acts[(acts["status"] == domain.ACTIVITY_SCHEDULED) & (acts["activity_datetime"] >= data.as_of)]
c4.metric("Scheduled ahead", f"{len(upcoming):,}")

st.divider()
st.subheader("Weekly activity by type")
ui.chart(charts.activity_trend_chart(metrics.activity_trend(acts, data.start, data.end)), "act_trend")

left, right = st.columns([2, 3], gap="large")
with left:
    st.subheader("Mix and attendance")
    mix = metrics.activity_mix(acts, data.start, data.end)
    mix["total"] = mix[domain.ACTIVITY_COMPLETED] + mix[domain.ACTIVITY_NO_SHOW]
    mix["share"] = mix["total"] / max(1, mix["total"].sum())
    st.dataframe(mix, hide_index=True, use_container_width=True, column_config={
        "activity_type": "Type", "total": "Logged",
        "share": st.column_config.ProgressColumn("Share", format="percent", min_value=0, max_value=1),
    })
with right:
    st.subheader("Upcoming schedule")
    if upcoming.empty:
        st.info("Nothing scheduled.", icon=":material/event_busy:")
    else:
        names = data.accounts.set_index("account_id")["account_name"]
        reps = data.reps.set_index("rep_id")["rep_name"]
        view = upcoming.sort_values("activity_datetime").assign(
            account=upcoming["account_id"].map(names), salesperson=upcoming["rep_id"].map(reps))
        st.dataframe(view[["activity_datetime", "activity_type", "account", "salesperson"]],
                     hide_index=True, use_container_width=True, height=300, column_config={
                         "activity_datetime": st.column_config.DatetimeColumn("When", format="ddd DD MMM, HH:mm"),
                         "activity_type": "Type", "account": "Account", "salesperson": "Salesperson"})

st.subheader("Activity log")
types = st.multiselect("Type", domain.ACTIVITY_TYPES, key="act_types", placeholder="All types")
log_view = period if not types else period[period["activity_type"].isin(types)]
names = data.accounts.set_index("account_id")["account_name"]
reps = data.reps.set_index("rep_id")["rep_name"]
log_view = log_view.sort_values("activity_datetime", ascending=False).assign(
    account=log_view["account_id"].map(names), salesperson=log_view["rep_id"].map(reps))
st.caption(f"{len(log_view):,} activities")
st.dataframe(log_view[["activity_datetime", "activity_type", "status", "account", "opportunity_id",
                       "salesperson", "duration_minutes"]],
             hide_index=True, use_container_width=True, height=360, column_config={
                 "activity_datetime": st.column_config.DatetimeColumn("When", format="DD MMM YYYY, HH:mm"),
                 "activity_type": "Type", "status": "Status", "account": "Account", "opportunity_id": "Opportunity",
                 "salesperson": "Salesperson", "duration_minutes": "Minutes"})
ui.download_button(log_view, "activity_log.csv")
