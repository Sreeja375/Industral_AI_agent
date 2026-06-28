"""
IndustrialBrain AI — Main Streamlit Dashboard
The landing page with system overview and navigation.
"""

import streamlit as st
import requests
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime

# ── Page Config ────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="IndustrialBrain AI",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "https://github.com/industrialbrain-ai",
        "About": "IndustrialBrain AI — ET AI Hackathon 2026",
    },
)

# ── API Config ─────────────────────────────────────────────────────────────────
import os
API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000")


def api_get(endpoint: str, default=None):
    """Safe API GET with fallback."""
    try:
        r = requests.get(f"{API_BASE}{endpoint}", timeout=5)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return default


# ── Custom CSS ─────────────────────────────────────────────────────────────────

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    * { font-family: 'Inter', sans-serif; }

    .stApp {
        background: linear-gradient(135deg, #0a0e1a 0%, #0d1530 50%, #091220 100%);
    }

    /* Hero banner */
    .hero-banner {
        background: linear-gradient(135deg, #1a2a6c 0%, #b21f1f 50%, #fdbb2d 100%);
        border-radius: 20px;
        padding: 40px;
        margin-bottom: 30px;
        text-align: center;
        box-shadow: 0 20px 60px rgba(0,0,0,0.5);
        position: relative;
        overflow: hidden;
    }
    .hero-banner::before {
        content: '';
        position: absolute;
        top: -50%;
        left: -50%;
        width: 200%;
        height: 200%;
        background: radial-gradient(circle, rgba(255,255,255,0.05) 0%, transparent 70%);
        animation: pulse 4s ease-in-out infinite;
    }
    @keyframes pulse {
        0%, 100% { transform: scale(1); }
        50% { transform: scale(1.05); }
    }
    .hero-title {
        font-size: 3rem;
        font-weight: 700;
        color: white;
        text-shadow: 0 0 30px rgba(255,200,0,0.5);
        margin: 0;
    }
    .hero-subtitle {
        font-size: 1.2rem;
        color: rgba(255,255,255,0.85);
        margin-top: 10px;
    }
    .hero-badge {
        display: inline-block;
        background: rgba(255,255,255,0.2);
        backdrop-filter: blur(10px);
        border: 1px solid rgba(255,255,255,0.3);
        border-radius: 20px;
        padding: 6px 16px;
        color: white;
        font-size: 0.8rem;
        margin-top: 15px;
    }

    /* Metric cards */
    .metric-card {
        background: rgba(255,255,255,0.05);
        backdrop-filter: blur(20px);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 16px;
        padding: 24px;
        text-align: center;
        transition: all 0.3s ease;
        height: 140px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
    }
    .metric-card:hover {
        border-color: rgba(100,200,255,0.4);
        box-shadow: 0 8px 32px rgba(100,200,255,0.1);
        transform: translateY(-4px);
    }
    .metric-value {
        font-size: 2.5rem;
        font-weight: 700;
        color: #60a5fa;
        line-height: 1;
    }
    .metric-label {
        font-size: 0.85rem;
        color: rgba(255,255,255,0.6);
        margin-top: 8px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .metric-icon {
        font-size: 1.5rem;
        margin-bottom: 8px;
    }

    /* Feature cards */
    .feature-card {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 14px;
        padding: 20px;
        margin-bottom: 12px;
        transition: all 0.3s ease;
    }
    .feature-card:hover {
        background: rgba(255,255,255,0.06);
        border-color: rgba(96,165,250,0.3);
    }
    .feature-title {
        color: #93c5fd;
        font-weight: 600;
        font-size: 1rem;
    }
    .feature-desc {
        color: rgba(255,255,255,0.6);
        font-size: 0.85rem;
        margin-top: 4px;
    }

    /* Status pill */
    .status-pill {
        display: inline-block;
        border-radius: 20px;
        padding: 4px 12px;
        font-size: 0.75rem;
        font-weight: 600;
    }
    .status-online { background: rgba(52,211,153,0.2); color: #34d399; border: 1px solid #34d399; }
    .status-offline { background: rgba(239,68,68,0.2); color: #ef4444; border: 1px solid #ef4444; }

    /* Section headers */
    .section-header {
        color: white;
        font-size: 1.4rem;
        font-weight: 600;
        padding-bottom: 12px;
        border-bottom: 1px solid rgba(255,255,255,0.1);
        margin-bottom: 20px;
    }

    /* Sidebar */
    .css-1d391kg, [data-testid="stSidebar"] {
        background: rgba(10,14,26,0.95) !important;
        border-right: 1px solid rgba(255,255,255,0.05);
    }

    /* Hide default Streamlit elements */
    #MainMenu { visibility: hidden; }
    footer { visibility: hidden; }
    header { visibility: hidden; }

    .stButton > button {
        background: linear-gradient(135deg, #3b82f6, #6366f1);
        color: white;
        border: none;
        border-radius: 10px;
        padding: 12px 24px;
        font-weight: 600;
        width: 100%;
        transition: all 0.3s ease;
    }
    .stButton > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 25px rgba(99,102,241,0.4);
    }
</style>
""", unsafe_allow_html=True)


# ── Sidebar ────────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("""
    <div style="text-align: center; padding: 20px 0 10px;">
        <div style="font-size: 2rem;">🧠</div>
        <div style="color: white; font-size: 1.1rem; font-weight: 700;">IndustrialBrain AI</div>
        <div style="color: rgba(255,255,255,0.5); font-size: 0.75rem;">v1.0.0 · ET AI Hackathon 2026</div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    # API Status
    health = api_get("/health")
    if health:
        st.markdown('<span class="status-pill status-online">● API Online</span>', unsafe_allow_html=True)
    else:
        st.markdown('<span class="status-pill status-offline">● API Offline</span>', unsafe_allow_html=True)
        st.caption("Start the backend: `python -m uvicorn backend.main:app --reload`")

    st.divider()

    st.markdown("**Navigation**")
    pages = {
        "🏠 Dashboard": "app",
        "📄 Document Upload": "pages/01_📄_Document_Upload",
        "🧠 Knowledge Graph": "pages/02_🧠_Knowledge_Graph",
        "💬 RAG Assistant": "pages/03_💬_RAG_Assistant",
        "🔧 Maintenance Intel": "pages/04_🔧_Maintenance_Intel",
        "✅ Compliance Check": "pages/05_✅_Compliance_Check",
        "📊 Analytics": "pages/06_📊_Analytics",
    }
    for page_name in pages:
        st.markdown(f"• {page_name}")

    st.divider()
    st.caption(f"⏰ {datetime.now().strftime('%H:%M:%S')}")


# ── Main Content ───────────────────────────────────────────────────────────────

# Hero Banner
st.markdown("""
<div class="hero-banner">
    <div class="hero-title">🧠 IndustrialBrain AI</div>
    <div class="hero-subtitle">
        AI-Powered Industrial Knowledge Intelligence Platform
    </div>
    <div class="hero-badge">🏆 ET AI Hackathon 2026 · Problem: AI for Industrial Knowledge Intelligence</div>
</div>
""", unsafe_allow_html=True)


# Dashboard Stats
st.markdown('<div class="section-header">📊 Live Dashboard</div>', unsafe_allow_html=True)

stats = api_get("/api/v1/analytics/dashboard")
if not stats:
    # Demo fallback data
    stats = {
        "total_documents": 47,
        "indexed_documents": 43,
        "total_equipment": 28,
        "total_chunks": 1847,
        "total_entities": 342,
        "compliance_score": 78.5,
        "open_maintenance_alerts": 6,
        "recent_incidents": 3,
    }

cols = st.columns(4)
metrics = [
    ("📄", stats.get("total_documents", 0), "Total Documents"),
    ("🏭", stats.get("total_equipment", 0), "Equipment Assets"),
    ("🧩", stats.get("total_chunks", 0), "Indexed Chunks"),
    ("🔍", stats.get("total_entities", 0), "Entities Extracted"),
]
for col, (icon, value, label) in zip(cols, metrics):
    with col:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon">{icon}</div>
            <div class="metric-value">{value:,}</div>
            <div class="metric-label">{label}</div>
        </div>
        """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

cols2 = st.columns(4)
metrics2 = [
    ("✅", f"{stats.get('compliance_score', 0):.1f}%", "Compliance Score"),
    ("⚠️", stats.get("open_maintenance_alerts", 0), "Open Alerts"),
    ("🔴", stats.get("recent_incidents", 0), "Recent Incidents (30d)"),
    ("📈", stats.get("indexed_documents", 0), "Indexed Documents"),
]
for col, (icon, value, label) in zip(cols2, metrics2):
    with col:
        st.markdown(f"""
        <div class="metric-card">
            <div class="metric-icon">{icon}</div>
            <div class="metric-value">{value}</div>
            <div class="metric-label">{label}</div>
        </div>
        """, unsafe_allow_html=True)


st.markdown("<br>", unsafe_allow_html=True)

# Two-column layout: Features + Recent Activity
col_left, col_right = st.columns([1.2, 1])

with col_left:
    st.markdown('<div class="section-header">🚀 Platform Features</div>', unsafe_allow_html=True)

    features = [
        ("📄", "Universal Document Ingestion", "PDF, DOCX, Excel — with OCR for scanned documents"),
        ("🕸️", "Knowledge Graph Generation", "Auto-extract entities and build Neo4j relationship graph"),
        ("💬", "Industrial RAG Assistant", "Ask questions about equipment, maintenance, and compliance"),
        ("🔧", "Maintenance Intelligence", "Failure prediction and root cause analysis with AI"),
        ("✅", "Compliance Auditing", "Factory Act, OISD, ISO 9001/45001 gap analysis"),
        ("📊", "Real-time Analytics", "Failure trends, risk rankings, incident dashboards"),
    ]

    for icon, title, desc in features:
        st.markdown(f"""
        <div class="feature-card">
            <div class="feature-title">{icon} {title}</div>
            <div class="feature-desc">{desc}</div>
        </div>
        """, unsafe_allow_html=True)

with col_right:
    st.markdown('<div class="section-header">📈 Compliance Overview</div>', unsafe_allow_html=True)

    # Compliance gauge chart
    score = stats.get("compliance_score", 78.5)
    fig_gauge = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=score,
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": "Overall Compliance", "font": {"color": "white", "size": 14}},
        delta={"reference": 80, "increasing": {"color": "#34d399"}, "decreasing": {"color": "#ef4444"}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": "rgba(255,255,255,0.5)"},
            "bar": {"color": "#3b82f6"},
            "bgcolor": "rgba(255,255,255,0.05)",
            "bordercolor": "rgba(255,255,255,0.1)",
            "steps": [
                {"range": [0, 50], "color": "rgba(239,68,68,0.2)"},
                {"range": [50, 75], "color": "rgba(251,191,36,0.2)"},
                {"range": [75, 100], "color": "rgba(52,211,153,0.2)"},
            ],
            "threshold": {
                "line": {"color": "#fdbb2d", "width": 3},
                "thickness": 0.75,
                "value": 80,
            },
        },
        number={"suffix": "%", "font": {"color": "white", "size": 36}},
    ))
    fig_gauge.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=280,
        margin=dict(l=20, r=20, t=40, b=10),
    )
    st.plotly_chart(fig_gauge, use_container_width=True)

    # Quick action buttons
    st.markdown('<div class="section-header">⚡ Quick Actions</div>', unsafe_allow_html=True)
    if st.button("📤 Upload Document"):
        st.switch_page("pages/01_📄_Document_Upload.py")
    if st.button("💬 Ask AI Assistant"):
        st.switch_page("pages/03_💬_RAG_Assistant.py")
    if st.button("✅ Run Compliance Check"):
        st.switch_page("pages/05_✅_Compliance_Check.py")


# Failure Trend mini-chart
st.markdown('<div class="section-header">📉 Failure Trend (12 Months)</div>', unsafe_allow_html=True)

trends_data = api_get("/api/v1/analytics/failure-trends")
if trends_data and trends_data.get("trends"):
    trend_list = trends_data["trends"]
else:
    # Demo data
    import random
    random.seed(42)
    months = ["Jul 2024", "Aug", "Sep", "Oct", "Nov", "Dec",
              "Jan 2025", "Feb", "Mar", "Apr", "May", "Jun"]
    trend_list = [{"month": m, "failure_count": random.randint(2, 15)} for m in months]

fig_trend = go.Figure()
fig_trend.add_trace(go.Scatter(
    x=[t["month"] for t in trend_list],
    y=[t["failure_count"] for t in trend_list],
    mode="lines+markers",
    name="Failures",
    line=dict(color="#3b82f6", width=2.5),
    marker=dict(size=7, color="#60a5fa"),
    fill="tozeroy",
    fillcolor="rgba(59,130,246,0.1)",
))
fig_trend.update_layout(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    height=200,
    margin=dict(l=10, r=10, t=10, b=10),
    xaxis=dict(showgrid=False, color="rgba(255,255,255,0.4)"),
    yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.05)", color="rgba(255,255,255,0.4)"),
    showlegend=False,
)
st.plotly_chart(fig_trend, use_container_width=True)


# Footer
st.markdown("""
<div style="text-align:center; padding: 30px 0 10px; color: rgba(255,255,255,0.3); font-size: 0.8rem;">
    🧠 IndustrialBrain AI · Built for ET AI Hackathon 2026 · 
    Powered by Google Gemini + LangChain + Neo4j + FAISS
</div>
""", unsafe_allow_html=True)
