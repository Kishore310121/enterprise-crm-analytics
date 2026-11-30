"""Entry point: streamlit run app.py"""
import streamlit as st

from crm_analytics import ui

st.set_page_config(page_title="CRM Sales Analytics", page_icon=":material/insights:", layout="wide")

try:
    ui.init_context()
except FileNotFoundError as exc:
    st.error(f"Data not found: {exc}", icon=":material/error:")
    st.code("python -m scripts.build_database --regenerate", language="bash")
    st.stop()

pages = [
    st.Page("views/morning_brief.py", title="Morning Brief", icon=":material/wb_sunny:", default=True),
    st.Page("views/pipeline.py", title="Opportunity Pipeline", icon=":material/filter_alt:"),
    st.Page("views/agent_execution.py", title="Agent Execution", icon=":material/groups:"),
    st.Page("views/activities.py", title="Activity Tracking", icon=":material/event_note:"),
    st.Page("views/accounts.py", title="Account Pipeline", icon=":material/apartment:"),
]
st.navigation(pages, position="sidebar").run()
