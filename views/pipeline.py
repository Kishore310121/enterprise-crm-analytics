"""Opportunity Pipeline: funnel, pipeline mix, bookings trend and a searchable deal list."""
import streamlit as st

from crm_analytics import charts, domain, metrics, ui

ctx = ui.get_context()
data = ctx.data
opps = data.opportunities

ui.page_header("Opportunity Pipeline",
               f"Open pipeline snapshot as of {data.as_of:%d %b %Y} · bookings and win rate for "
               f"{data.start:%d %b %Y} – {data.end:%d %b %Y}")

if opps.empty:
    ui.empty_state()
    st.stop()

k = metrics.pipeline_kpis(opps, data.start, data.end)
c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Open pipeline", metrics.format_inr(k.open_value), f"{k.open_count} deals", delta_color="off", delta_arrow="off")
c2.metric("New pipeline", metrics.format_inr(k.new_pipeline_value), f"{k.new_count} created", delta_color="off", delta_arrow="off")
c3.metric("Won", metrics.format_inr(k.won_value), f"{k.won_count} deals", delta_color="off", delta_arrow="off")
c4.metric("Win rate", metrics.format_pct(k.win_rate), f"{k.won_count} won / {k.lost_count} lost", delta_color="off", delta_arrow="off")
c5.metric("Avg won deal", metrics.format_inr(k.avg_won_deal))
c6.metric("Avg sales cycle", "-" if k.avg_cycle_days is None else f"{k.avg_cycle_days:.0f} days")

st.divider()
left, right = st.columns(2, gap="large")
with left:
    st.subheader("Funnel by stage")
    ui.chart(charts.stage_funnel_chart(metrics.stage_funnel(opps)), "pipe_funnel")
with right:
    st.subheader("Bookings by month")
    ui.chart(charts.monthly_bookings_chart(metrics.monthly_bookings(opps, data.start, data.end)), "pipe_bookings")

a, b, c = st.columns(3, gap="large")
with a:
    st.subheader("Open pipeline by unit")
    ui.chart(charts.value_bar_chart(metrics.pipeline_by(opps, "business_unit"), "business_unit",
                                    height=230, color_by_entity=True), "pipe_bu")
with b:
    st.subheader("Open pipeline by region")
    ui.chart(charts.value_bar_chart(metrics.pipeline_by(opps, "region"), "region",
                                    height=230, color_by_entity=True), "pipe_region")
with c:
    st.subheader("Why deals were lost")
    losses = metrics.loss_reasons(opps, data.start, data.end)
    ui.chart(charts.value_bar_chart(losses, "loss_reason", height=230), "pipe_losses")

st.subheader("Opportunities")
f1, f2, f3 = st.columns([2, 2, 1])
search = f1.text_input("Search account or opportunity", placeholder="e.g. Zenith", key="pipe_search")
stages = f2.multiselect("Stage", domain.ALL_STAGES, default=domain.OPEN_STAGES, key="pipe_stages")
min_lakhs = f3.number_input("Min amount (₹ L)", min_value=0.0, value=0.0, step=1.0, key="pipe_min")

reps = data.reps.set_index("rep_id")["rep_name"]
table = opps.assign(salesperson=opps["owner_rep_id"].map(reps), amount_lakhs=ui.lakhs(opps["amount"]))
if stages:
    table = table[table["stage"].isin(stages)]
if search:
    table = table[table["opportunity_name"].str.contains(search, case=False, regex=False)]
table = table[table["amount_lakhs"] >= min_lakhs].sort_values("amount", ascending=False)

st.caption(f"{len(table):,} opportunities · {metrics.format_inr(table['amount'].sum())}")
if table.empty:
    ui.empty_state("No opportunities match this search.")
else:
    st.dataframe(
        table[["opportunity_id", "opportunity_name", "stage", "probability", "amount_lakhs", "opportunity_type",
               "lead_source", "business_unit", "region", "salesperson", "created_date", "expected_close_date"]],
        hide_index=True, use_container_width=True, height=420,
        column_config={
            "opportunity_id": "ID", "opportunity_name": "Opportunity", "stage": "Stage",
            "probability": st.column_config.ProgressColumn("Probability", format="%d%%", min_value=0, max_value=100),
            "amount_lakhs": st.column_config.NumberColumn("Amount (₹ L)", format="%.1f"),
            "opportunity_type": "Type", "lead_source": "Source", "business_unit": "Unit", "region": "Region",
            "salesperson": "Owner",
            "created_date": st.column_config.DateColumn("Created", format="DD MMM YYYY"),
            "expected_close_date": st.column_config.DateColumn("Expected close", format="DD MMM YYYY"),
        },
    )
    ui.download_button(table.drop(columns=["amount_lakhs"]), "opportunities.csv")
