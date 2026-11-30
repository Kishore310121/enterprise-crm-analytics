"""Account Pipeline: account-level roll-up with search and a single-account 360 view."""
import streamlit as st

from crm_analytics import domain, metrics, ui

ctx = ui.get_context()
data = ctx.data

ui.page_header("Account Pipeline", f"Open pipeline, bookings and engagement per account · as of {data.as_of:%d %b %Y}")

if data.accounts.empty:
    ui.empty_state()
    st.stop()

roll = metrics.account_pipeline(data.accounts, data.opportunities, data.activities, data.reps, data.as_of)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Accounts", f"{len(roll):,}")
c2.metric("With open pipeline", f"{int((roll['open_deals'] > 0).sum()):,}")
c3.metric("Customers", f"{int((roll['account_status'] == 'Customer').sum()):,}")
quiet = roll[(roll["open_deals"] > 0) & (roll["days_since_activity"] > ctx.settings.stale_days)]
c4.metric(f"Open but quiet {ctx.settings.stale_days}+ days", f"{len(quiet):,}")

st.divider()
f1, f2, f3 = st.columns([2, 2, 1])
search = f1.text_input("Search accounts", placeholder="Account name or city", key="acc_search")
statuses = f2.multiselect("Status", ["Prospect", "Customer", "Churned"], key="acc_status", placeholder="All")
only_open = f3.toggle("Only with open deals", value=True, key="acc_open")

table = roll
if search:
    needle = search.lower()
    table = table[table["account_name"].str.lower().str.contains(needle, regex=False)
                  | table["city"].str.lower().str.contains(needle, regex=False)]
if statuses:
    table = table[table["account_status"].isin(statuses)]
if only_open:
    table = table[table["open_deals"] > 0]

st.caption(f"{len(table):,} accounts · open pipeline {metrics.format_inr(table['open_value'].sum())}")
if table.empty:
    ui.empty_state("No accounts match this search.")
    st.stop()

st.dataframe(
    table.assign(open_lakhs=ui.lakhs(table["open_value"]), weighted_lakhs=ui.lakhs(table["weighted_value"]),
                 won_lakhs=ui.lakhs(table["lifetime_won"]))[
        ["account_name", "account_status", "industry", "city", "business_unit", "rep_name", "open_deals",
         "open_lakhs", "weighted_lakhs", "won_lakhs", "last_activity", "next_activity"]],
    hide_index=True, use_container_width=True, height=380,
    column_config={
        "account_name": "Account", "account_status": "Status", "industry": "Industry", "city": "City",
        "business_unit": "Unit", "rep_name": "Owner", "open_deals": "Open deals",
        "open_lakhs": st.column_config.NumberColumn("Open (₹ L)", format="%.1f"),
        "weighted_lakhs": st.column_config.NumberColumn("Weighted (₹ L)", format="%.1f"),
        "won_lakhs": st.column_config.NumberColumn("Lifetime won (₹ L)", format="%.1f"),
        "last_activity": st.column_config.DatetimeColumn("Last activity", format="DD MMM YYYY"),
        "next_activity": st.column_config.DatetimeColumn("Next activity", format="DD MMM YYYY"),
    },
)
ui.download_button(table, "account_pipeline.csv")

st.subheader("Account 360")
labels = dict(zip(table["account_id"], table["account_name"]))
account_id = st.selectbox("Account", list(labels), format_func=labels.get, key="acc_pick")
acc = table.set_index("account_id").loc[account_id]
st.markdown(f"**{acc['account_name']}** · {acc['industry']} · {acc['city']} · {acc['employee_count']:,} employees · "
            f"owner {acc['rep_name']} · {acc['account_status']}")

acc_opps = data.opportunities[data.opportunities["account_id"] == account_id].sort_values("created_date", ascending=False)
acc_acts = data.activities[data.activities["account_id"] == account_id].sort_values("activity_datetime", ascending=False)
left, right = st.columns([3, 2], gap="large")
with left:
    st.markdown("**Opportunities**")
    st.dataframe(acc_opps.assign(amount_lakhs=ui.lakhs(acc_opps["amount"]))[
                     ["opportunity_id", "opportunity_type", "stage", "amount_lakhs", "created_date",
                      "expected_close_date", "closed_date"]],
                 hide_index=True, use_container_width=True, column_config={
                     "opportunity_id": "ID", "opportunity_type": "Type", "stage": "Stage",
                     "amount_lakhs": st.column_config.NumberColumn("₹ L", format="%.1f"),
                     "created_date": st.column_config.DateColumn("Created", format="DD MMM YY"),
                     "expected_close_date": st.column_config.DateColumn("Expected", format="DD MMM YY"),
                     "closed_date": st.column_config.DateColumn("Closed", format="DD MMM YY")})
with right:
    st.markdown("**Recent activity**")
    st.dataframe(acc_acts.head(15)[["activity_datetime", "activity_type", "status"]],
                 hide_index=True, use_container_width=True, column_config={
                     "activity_datetime": st.column_config.DatetimeColumn("When", format="DD MMM YY, HH:mm"),
                     "activity_type": "Type", "status": "Status"})
