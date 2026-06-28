import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os

st.set_page_config(page_title="Maintenance Intelligence", page_icon="🔧", layout="wide")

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
    .intel-card {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 12px;
        padding: 20px;
        margin-bottom: 20px;
    }
    .intel-header {
        color: #93c5fd;
        font-size: 1.2rem;
        font-weight: 600;
        margin-bottom: 15px;
        border-bottom: 1px solid rgba(255,255,255,0.1);
        padding-bottom: 10px;
    }
    .rca-box {
        background: rgba(0,0,0,0.2);
        border-left: 4px solid #ef4444;
        padding: 15px;
        border-radius: 0 8px 8px 0;
        margin-bottom: 15px;
    }
    .risk-high { color: #ef4444; font-weight: bold; }
    .risk-med { color: #f59e0b; font-weight: bold; }
    .risk-low { color: #10b981; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

st.title("🔧 Maintenance Intelligence")
st.markdown("AI-driven failure prediction, root cause analysis, and maintenance recommendations based on historical data.")

# ── Data Fetching ──
equipment_list = []
try:
    eq_res = requests.get(f"{API_BASE}/api/v1/maintenance/equipment")
    if eq_res.status_code == 200:
        equipment_list = eq_res.json().get("equipment", [])
except Exception:
    pass

# ── Controls ──
col_ctrl, _ = st.columns([1, 2])
with col_ctrl:
    eq_options = ["All Equipment"] + [f"{eq['asset_name']} ({eq['asset_id']})" for eq in equipment_list]
    selected_eq = st.selectbox("Select Equipment for Analysis", eq_options)
    
    if selected_eq == "All Equipment":
        eq_id = None
    else:
        eq_id = selected_eq.split("(")[-1].strip(")")

    analyze_btn = st.button("Run AI Maintenance Analysis 🚀", type="primary", use_container_width=True)

st.divider()

if analyze_btn:
    with st.spinner("Analyzing maintenance records and generating insights using AI..."):
        try:
            payload = {"analysis_type": "full"}
            if eq_id:
                payload["equipment_id"] = eq_id
                
            res = requests.post(f"{API_BASE}/api/v1/maintenance/analyze", json=payload)
            
            if res.status_code == 200:
                analysis = res.json()
                
                # Header Summary
                st.markdown(f"### AI Analysis Summary")
                st.info(analysis.get("summary", "Analysis complete."))
                
                c1, c2, c3 = st.columns(3)
                risk_score = analysis.get("risk_score", 0)
                risk_class = "risk-high" if risk_score >= 7 else "risk-med" if risk_score >= 4 else "risk-low"
                
                with c1: st.metric("Overall Risk Score", f"{risk_score}/10")
                with c2: st.metric("Predicted Failures", len(analysis.get("failure_predictions", [])))
                with c3: st.metric("Recommendations", len(analysis.get("maintenance_recommendations", [])))
                
                st.markdown("<br>", unsafe_allow_html=True)
                
                # Three Column Layout for detailed results
                col_pred, col_rca, col_rec = st.columns(3)
                
                with col_pred:
                    st.markdown('<div class="intel-card"><div class="intel-header">🔮 Failure Predictions</div>', unsafe_allow_html=True)
                    preds = analysis.get("failure_predictions", [])
                    if not preds:
                        st.success("No imminent failures predicted.")
                    
                    for p in preds:
                        prob = p.get('probability', 0) * 100
                        st.markdown(f"""
                        **{p.get('failure_mode')}**
                        - Probability: {prob:.0f}%
                        - Est. Days: {p.get('estimated_days_to_failure')} days
                        - Indicators: {', '.join(p.get('indicators', []))}
                        """, unsafe_allow_html=True)
                        st.progress(p.get('probability', 0))
                        st.markdown("---")
                    st.markdown('</div>', unsafe_allow_html=True)
                    
                with col_rca:
                    st.markdown('<div class="intel-card"><div class="intel-header">🔍 Root Cause Analysis</div>', unsafe_allow_html=True)
                    rcas = analysis.get("root_cause_analysis", [])
                    if not rcas:
                        st.info("No historical failures found for RCA.")
                        
                    for rca in rcas:
                        st.markdown(f"""
                        <div class="rca-box">
                            <b>Event:</b> {rca.get('failure_event')}<br><br>
                            <b>Root Cause:</b><br>{rca.get('primary_cause')}<br><br>
                            <b>Causal Chain:</b><br>
                            <i>{rca.get('causal_chain')}</i>
                        </div>
                        """, unsafe_allow_html=True)
                    st.markdown('</div>', unsafe_allow_html=True)
                    
                with col_rec:
                    st.markdown('<div class="intel-card"><div class="intel-header">📋 Recommendations</div>', unsafe_allow_html=True)
                    recs = analysis.get("maintenance_recommendations", [])
                    if not recs:
                        st.info("No specific recommendations at this time.")
                        
                    for r in recs:
                        prio = r.get("priority", "Medium")
                        icon = "🔴" if prio == "Critical" else "🟠" if prio == "High" else "🟡"
                        st.markdown(f"""
                        **{icon} {r.get('action')}**
                        - **Priority:** {prio} (Deadline: {r.get('deadline')})
                        - **ROI Justification:** {r.get('roi_justification')}
                        """)
                        st.markdown("---")
                    st.markdown('</div>', unsafe_allow_html=True)
                    
            else:
                st.error("Failed to generate analysis.")
        except Exception as e:
            st.error(f"Error connecting to AI service: {e}")

else:
    # Default View: Risk Dashboard
    st.markdown("### 🚨 Fleet Risk Dashboard")
    try:
        res = requests.get(f"{API_BASE}/api/v1/maintenance/risk-scores")
        if res.status_code == 200:
            scores = res.json().get("risk_scores", [])
            if scores:
                df = pd.DataFrame(scores)
                
                col_chart, col_table = st.columns([1, 1])
                
                with col_chart:
                    fig = px.bar(
                        df.head(10), 
                        x="equipment_name", 
                        y="risk_score", 
                        color="risk_score",
                        color_continuous_scale="RdYlGn_r",
                        title="Top 10 At-Risk Equipment",
                        labels={"equipment_name": "Equipment", "risk_score": "Risk Score (0-10)"}
                    )
                    fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                    st.plotly_chart(fig, use_container_width=True)
                
                with col_table:
                    st.markdown("**Risk Registry**")
                    st.dataframe(
                        df[["equipment_id", "equipment_name", "risk_score", "failure_count", "last_maintenance"]],
                        use_container_width=True,
                        hide_index=True
                    )
            else:
                st.info("No maintenance risk data available. Please upload maintenance documents and allow time for analysis.")
    except Exception:
        st.warning("Could not load risk scores.")
