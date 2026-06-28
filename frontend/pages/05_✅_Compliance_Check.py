import streamlit as st
import requests
import pandas as pd
import plotly.graph_objects as go
import os

st.set_page_config(page_title="Compliance Check", page_icon="✅", layout="wide")

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000")

# ── Custom CSS ──
st.markdown("""
<style>
    .stApp {
        background: linear-gradient(135deg, #0a0e1a 0%, #0d1530 50%, #091220 100%);
        color: white;
    }
    .css-1d391kg, [data-testid="stSidebar"] {
        background: rgba(10,14,26,0.95) !important;
        border-right: 1px solid rgba(255,255,255,0.05);
    }
    .gap-card {
        background: rgba(255,255,255,0.05);
        border-left: 4px solid #3b82f6;
        padding: 15px;
        border-radius: 0 8px 8px 0;
        margin-bottom: 15px;
    }
    .gap-critical { border-left-color: #ef4444; }
    .gap-high { border-left-color: #f97316; }
    .gap-medium { border-left-color: #eab308; }
    
    .status-badge {
        display: inline-block;
        padding: 4px 10px;
        border-radius: 12px;
        font-size: 0.75rem;
        font-weight: 600;
    }
    .status-Compliant { background: rgba(52,211,153,0.2); color: #34d399; }
    .status-Non-Compliant { background: rgba(239,68,68,0.2); color: #ef4444; }
    .status-Partial { background: rgba(251,191,36,0.2); color: #fbbf24; }
</style>
""", unsafe_allow_html=True)

st.title("✅ AI Compliance Auditing")
st.markdown("Run automated gap analysis on documents against industrial regulations (Factory Act, OISD, ISO).")

# ── Fetch Initial Data ──
available_docs = []
try:
    doc_res = requests.get(f"{API_BASE}/api/v1/documents/?status=indexed&limit=100")
    if doc_res.status_code == 200:
        available_docs = doc_res.json().get("documents", [])
except Exception:
    pass

available_standards = {}
try:
    std_res = requests.get(f"{API_BASE}/api/v1/compliance/standards")
    if std_res.status_code == 200:
        available_standards = std_res.json().get("standards", {})
except Exception:
    pass

if not available_docs:
    st.info("No indexed documents available for compliance checking. Please upload and wait for indexing.")
    st.stop()

# ── Controls ──
col1, col2 = st.columns([1, 1])

with col1:
    doc_options = {d["id"]: f"{d['original_filename']} ({d['doc_type']})" for d in available_docs}
    selected_doc_id = st.selectbox("Select Document to Audit", options=list(doc_options.keys()), format_func=lambda x: doc_options[x])

with col2:
    if available_standards:
        selected_stds = st.multiselect(
            "Select Regulatory Standards",
            options=list(available_standards.keys()),
            default=["Factory Act", "OISD"] if "Factory Act" in available_standards else list(available_standards.keys())[:2]
        )
    else:
        selected_stds = st.text_input("Standards (comma separated)", "Factory Act, OISD").split(",")

run_audit = st.button("Run Compliance Audit 🔍", type="primary", use_container_width=True)

st.divider()

if run_audit:
    if not selected_stds:
        st.error("Please select at least one standard.")
    else:
        with st.spinner(f"AI Agent is auditing '{doc_options[selected_doc_id]}' against selected standards..."):
            try:
                payload = {
                    "document_id": selected_doc_id,
                    "standards": [s.strip() for s in selected_stds]
                }
                res = requests.post(f"{API_BASE}/api/v1/compliance/check", json=payload, timeout=60)
                
                if res.status_code == 200:
                    report = res.json()
                    
                    # Score overview
                    c1, c2, c3, c4 = st.columns(4)
                    score = report.get('overall_score', 0)
                    score_color = "normal" if score >= 80 else "off" if score >= 50 else "inverse"
                    
                    with c1: st.metric("Overall Score", f"{score:.1f}%")
                    with c2: st.metric("Audit Readiness", report.get('audit_readiness'))
                    with c3: st.metric("Compliant Clauses", report.get('compliant_count', 0))
                    with c4: st.metric("Gaps Found", report.get('non_compliant_count', 0) + report.get('partial_count', 0))
                    
                    st.markdown("### Detailed Gap Analysis")
                    
                    # Tabs for each standard
                    standards_checked = list(set(g.get("standard") for g in report.get("gaps", [])))
                    if standards_checked:
                        tabs = st.tabs(standards_checked)
                        
                        for i, std in enumerate(standards_checked):
                            with tabs[i]:
                                std_gaps = [g for g in report.get("gaps", []) if g.get("standard") == std]
                                
                                for gap in std_gaps:
                                    status = gap.get("status")
                                    if status == "Compliant":
                                        continue  # Skip compliant for brevity unless requested
                                        
                                    priority = gap.get("priority", "Medium").lower()
                                    p_class = f"gap-{priority}"
                                    
                                    st.markdown(f"""
                                    <div class="gap-card {p_class}">
                                        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
                                            <b>{gap.get('clause')}</b>
                                            <span class="status-badge status-{status}">{status}</span>
                                        </div>
                                        <div style="font-size: 0.9rem; margin-bottom: 8px;">
                                            <b>Requirement:</b> {gap.get('requirement')}
                                        </div>
                                        <div style="color: #ef4444; font-size: 0.9rem; margin-bottom: 8px;">
                                            <b>Identified Gap:</b> {gap.get('gap_description')}
                                        </div>
                                        <div style="color: #34d399; font-size: 0.9rem;">
                                            <b>Recommendation:</b> {gap.get('recommendation')}
                                        </div>
                                    </div>
                                    """, unsafe_allow_html=True)
                                    
                                if not any(g.get("status") != "Compliant" for g in std_gaps):
                                    st.success(f"No gaps identified for {std}. Fully compliant.")
                    
                else:
                    st.error(f"Audit failed: {res.json().get('detail', 'Unknown error')}")
            except Exception as e:
                st.error(f"Connection error: {e}")

else:
    # Default view: summary dashboard
    st.markdown("### Fleet Compliance Summary")
    try:
        sum_res = requests.get(f"{API_BASE}/api/v1/compliance/summary")
        if sum_res.status_code == 200:
            summary = sum_res.json()
            
            if summary.get("total_checks", 0) == 0:
                st.info("No compliance checks run yet. Select a document above to begin.")
            else:
                col_chart, col_stats = st.columns([1, 1])
                
                with col_chart:
                    # Donut chart
                    labels = ['Compliant', 'Non-Compliant', 'Partial']
                    values = [summary.get('compliant', 0), summary.get('non_compliant', 0), summary.get('partial', 0)]
                    colors = ['#34d399', '#ef4444', '#fbbf24']
                    
                    fig = go.Figure(data=[go.Pie(labels=labels, values=values, hole=.6, marker_colors=colors)])
                    fig.update_layout(
                        title="Overall Clause Compliance",
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                        font=dict(color="white")
                    )
                    st.plotly_chart(fig, use_container_width=True)
                    
                with col_stats:
                    st.markdown("#### Performance by Standard")
                    by_std = summary.get("by_standard", {})
                    for std, counts in by_std.items():
                        total = sum(counts.values())
                        if total > 0:
                            comp = counts.get('compliant', 0)
                            pct = (comp / total) * 100
                            st.markdown(f"**{std}**")
                            st.progress(comp / total)
                            st.caption(f"{comp}/{total} clauses compliant ({pct:.1f}%)")
                            
        else:
            st.warning("Failed to load compliance summary.")
    except Exception:
        pass
