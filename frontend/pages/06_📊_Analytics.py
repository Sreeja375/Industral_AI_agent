import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import os

st.set_page_config(page_title="Analytics Dashboard", page_icon="📊", layout="wide")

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
    .chart-container {
        background: rgba(255,255,255,0.02);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 12px;
        padding: 15px;
        margin-bottom: 20px;
    }
</style>
""", unsafe_allow_html=True)

st.title("📊 Platform Analytics")
st.markdown("Detailed reporting and visualizations for operations, maintenance, and compliance.")

with st.spinner("Loading analytics data..."):
    try:
        res = requests.get(f"{API_BASE}/api/v1/analytics/full", timeout=10)
        
        if res.status_code == 200:
            data = res.json()
            
            # Top metrics row
            stats = data.get("dashboard_stats", {})
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Indexed Documents", stats.get("indexed_documents", 0))
            c2.metric("Total Equipment", stats.get("total_equipment", 0))
            c3.metric("Extracted Entities", f"{stats.get('total_entities', 0):,}")
            c4.metric("Knowledge Graph Nodes", stats.get("total_entities", 0)) # Approximation for UI
            
            st.divider()
            
            col_left, col_right = st.columns([1.5, 1])
            
            with col_left:
                st.markdown('<div class="chart-container">', unsafe_allow_html=True)
                st.subheader("Equipment Risk Ranking")
                risk_data = data.get("equipment_risk_ranking", [])
                
                if risk_data:
                    df_risk = pd.DataFrame(risk_data)
                    fig_risk = px.bar(
                        df_risk.head(15),
                        x="risk_score",
                        y="equipment_name",
                        orientation='h',
                        color="risk_score",
                        color_continuous_scale="RdYlGn_r",
                        hover_data=["failure_count"],
                        title="Top At-Risk Equipment"
                    )
                    fig_risk.update_layout(
                        paper_bgcolor="rgba(0,0,0,0)", 
                        plot_bgcolor="rgba(0,0,0,0)",
                        yaxis={'categoryorder':'total ascending'}
                    )
                    st.plotly_chart(fig_risk, use_container_width=True)
                else:
                    st.info("No equipment risk data available yet.")
                st.markdown('</div>', unsafe_allow_html=True)
                
            with col_right:
                st.markdown('<div class="chart-container">', unsafe_allow_html=True)
                st.subheader("Incident Categories")
                incidents = data.get("incident_categories", {})
                
                if incidents:
                    labels = list(incidents.keys())
                    values = list(incidents.values())
                    
                    fig_inc = go.Figure(data=[go.Pie(
                        labels=labels, 
                        values=values, 
                        hole=.4,
                        marker=dict(colors=px.colors.qualitative.Set2)
                    )])
                    fig_inc.update_layout(
                        paper_bgcolor="rgba(0,0,0,0)", 
                        plot_bgcolor="rgba(0,0,0,0)",
                        legend=dict(orientation="h", yanchor="bottom", y=-0.2, xanchor="center", x=0.5)
                    )
                    st.plotly_chart(fig_inc, use_container_width=True)
                else:
                    st.info("No incident data available.")
                st.markdown('</div>', unsafe_allow_html=True)
                
            st.markdown('<div class="chart-container">', unsafe_allow_html=True)
            st.subheader("Historical Failure Trend")
            trends = data.get("failure_trends", [])
            
            if trends:
                df_trends = pd.DataFrame(trends)
                
                fig_trend = go.Figure()
                fig_trend.add_trace(go.Scatter(
                    x=df_trends["month"],
                    y=df_trends["failure_count"],
                    mode="lines+markers",
                    fill="tozeroy",
                    line=dict(color="#ef4444", width=3),
                    marker=dict(size=8)
                ))
                fig_trend.update_layout(
                    paper_bgcolor="rgba(0,0,0,0)", 
                    plot_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(showgrid=False),
                    yaxis=dict(showgrid=True, gridcolor="rgba(255,255,255,0.1)")
                )
                st.plotly_chart(fig_trend, use_container_width=True)
            else:
                st.info("No historical trend data available.")
            st.markdown('</div>', unsafe_allow_html=True)
            
        else:
            st.error("Failed to load analytics data.")
    except Exception as e:
        st.error(f"Cannot connect to analytics service: {e}")
