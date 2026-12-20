import streamlit as st

from src.database import connect, history, reviewed
from src.pipeline import replay
from ui.pages import analytics, overview, settings, table, workspace

st.set_page_config(page_title="Kelvin Support", layout="wide")
st.markdown(
    """<style>
.block-container{max-width:1450px;padding-top:3.4rem}
.block-container{container-type:inline-size}
@container (max-width:810px){
 [data-testid=stHorizontalBlock]:has([data-testid=stMetric]){display:grid!important;grid-template-columns:repeat(3,minmax(0,1fr))}
 [data-testid=stHorizontalBlock]:has([data-testid=stMetric]) [data-testid=stColumn]{width:100%!important;min-width:0!important}
}
@container (max-width:660px){
 [data-testid=stHorizontalBlock]:not(:has([data-testid=stMetric])){flex-direction:column!important}
 [data-testid=stColumn]{width:100%!important;flex:auto!important}
}
@container (max-width:440px){
 [data-testid=stHorizontalBlock]:has([data-testid=stMetric]){grid-template-columns:repeat(2,minmax(0,1fr))}
}
[data-testid=stMetricLabel] p{white-space:normal!important}
[data-testid=stCaptionContainer]{color:#4a6076}
[data-testid=stMetric],[data-testid=stVerticalBlockBorderWrapper]{background:white;border-radius:12px}
[data-testid=stSidebar] [role=radiogroup]{gap:12px}
[data-testid=stSidebar] [role=radiogroup] label{padding:7px 12px;width:100%}
[data-testid=stSidebar] label:has(input:checked){background:#214566;border-radius:9px}
h1,h2,h3{letter-spacing:-.03em}
</style>""",
    unsafe_allow_html=True,
)
with st.sidebar:
    st.title("Kelvin Support")
    st.write("Customer Operations Workspace")
    st.divider()
    page = st.radio(
        "Workspace",
        [
            "Overview",
            "Inbox",
            "Review Queue",
            "Escalations",
            "Analytics",
            "Audit History",
            "Settings",
        ],
        label_visibility="collapsed",
    )
    st.divider()
    reviewer = st.selectbox(
        "Local reviewer", ["Local", "Operator A", "Operator B", "Supervisor"]
    )
if "rows" not in st.session_state:
    st.session_state.rows = replay(allow_model=not globals().get("PUBLIC_DEMO"))
if globals().get("PUBLIC_DEMO") and "demo_db" not in st.session_state:
    st.session_state.demo_db = connect(memory=True)
events = history(st.session_state.get("demo_db"))
latest = {e["message_id"]: e for e in events}
rows = [
    reviewed(item, latest.get(item["message_id"], {})) for item in st.session_state.rows
]
rows.sort(key=lambda r: r["priority"])
st.badge("SUPERVISED PILOT — EXTERNAL SENDING DISABLED", color="blue")
st.title(page)
if "demo_db" in st.session_state:
    st.info(
        "Public demo with fictional data. Reviews are private to this session and reset on refresh. Do not enter personal information."
    )
if notice := st.session_state.pop("review_notice", None):
    st.toast(notice)
if not rows:
    st.info("No messages in this sample.")
    st.stop()
st.caption(
    f"Ticket snapshot  ·  {rows[0]['ticket_exported_at']}  ·  Historical replay, no live tracking"
)
if page == "Overview":
    overview(rows)
elif page == "Analytics":
    analytics(rows, events)
elif page == "Audit History":
    table(
        events[::-1],
        "reviewed_at reviewer message_id previous status edited_reply correction reason",
    )
elif page == "Settings":
    settings(rows)
else:
    workspace(rows, page, latest, reviewer)
