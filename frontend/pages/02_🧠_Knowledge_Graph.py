import streamlit as st
import requests
import os
from pyvis.network import Network
import tempfile
import json

st.set_page_config(page_title="Knowledge Graph", page_icon="🧠", layout="wide")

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
    .stat-box {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.1);
        border-radius: 10px;
        padding: 15px;
        text-align: center;
    }
    .stat-value { font-size: 1.8rem; font-weight: 700; color: #60a5fa; }
    .stat-label { font-size: 0.8rem; color: #9ca3af; text-transform: uppercase; }
</style>
""", unsafe_allow_html=True)

st.title("🧠 Industrial Knowledge Graph")
st.markdown("Visualise relationships automatically extracted from industrial documents using Neo4j.")

# Check Neo4j status
try:
    stats_res = requests.get(f"{API_BASE}/api/v1/graph/stats", timeout=5)
    if stats_res.status_code == 200:
        data = stats_res.json()
        if not data.get("available", False):
            st.error("Neo4j is not available. Please ensure the Neo4j database is running and credentials are correct in .env.")
            st.stop()
            
        stats = data.get("stats", {})
        
        # Display stats
        c1, c2, c3, c4, c5 = st.columns(5)
        with c1: st.markdown(f'<div class="stat-box"><div class="stat-value">{stats.get("equipment", 0)}</div><div class="stat-label">Equipment</div></div>', unsafe_allow_html=True)
        with c2: st.markdown(f'<div class="stat-box"><div class="stat-value">{stats.get("failuremode", 0)}</div><div class="stat-label">Failures</div></div>', unsafe_allow_html=True)
        with c3: st.markdown(f'<div class="stat-box"><div class="stat-value">{stats.get("maintenanceevent", 0)}</div><div class="stat-label">Maintenance</div></div>', unsafe_allow_html=True)
        with c4: st.markdown(f'<div class="stat-box"><div class="stat-value">{stats.get("regulation", 0)}</div><div class="stat-label">Regulations</div></div>', unsafe_allow_html=True)
        with c5: st.markdown(f'<div class="stat-box"><div class="stat-value">{stats.get("relationships", 0)}</div><div class="stat-label">Relationships</div></div>', unsafe_allow_html=True)
        
    else:
        st.warning("Could not fetch graph stats.")
except Exception:
    st.error("Cannot connect to backend API.")
    st.stop()

st.divider()

# Graph Rendering
col_viz, col_ctrl = st.columns([3, 1])

with col_ctrl:
    st.subheader("Controls")
    node_limit = st.slider("Node Limit", 50, 500, 200, step=50)
    
    st.markdown("### Search")
    search_q = st.text_input("Search Entities", placeholder="e.g. Pump, Boiler...")
    
    st.markdown("### Insights")
    if st.button("Find Repeated Failures"):
        res = requests.get(f"{API_BASE}/api/v1/graph/repeated-failures")
        if res.status_code == 200:
            failures = res.json().get("repeated_failures", [])
            for f in failures:
                st.info(f"**{f['name']}** ({f['asset_id']}): {f['failure_count']} failures")
        else:
            st.error("Failed to fetch insights.")

with col_viz:
    with st.spinner("Generating Knowledge Graph..."):
        try:
            # Fetch graph data
            graph_res = requests.get(f"{API_BASE}/api/v1/graph/?limit={node_limit}")
            if graph_res.status_code == 200:
                graph_data = graph_res.json()
                nodes = graph_data.get("nodes", [])
                edges = graph_data.get("edges", [])
                
                if not nodes:
                    st.info("Graph is empty. Upload documents to populate the knowledge graph.")
                else:
                    # Create PyVis network
                    net = Network(height="600px", width="100%", bgcolor="#091220", font_color="white", directed=True)
                    
                    # Colors mapping
                    color_map = {
                        "Equipment": "#3b82f6",    # Blue
                        "FailureMode": "#ef4444",  # Red
                        "MaintenanceEvent": "#fbbf24", # Yellow
                        "Regulation": "#34d399",   # Green
                        "Document": "#9ca3af"      # Gray
                    }
                    
                    # Add nodes
                    for n in nodes:
                        n_type = n["type"]
                        color = color_map.get(n_type, "#9ca3af")
                        
                        # Handle search highlighting
                        size = 20
                        if search_q and search_q.lower() in n["label"].lower():
                            color = "#fdbb2d"  # Highlight color
                            size = 35
                            
                        title = f"{n_type}\n{json.dumps(n['properties'], indent=2)}"
                        
                        net.add_node(
                            n["id"], 
                            label=n["label"], 
                            title=title, 
                            color=color, 
                            size=size,
                            group=n_type
                        )
                        
                    # Add edges
                    for e in edges:
                        net.add_edge(
                            e["source"], 
                            e["target"], 
                            title=e["relationship"],
                            label=e["relationship"],
                            color="rgba(255,255,255,0.2)"
                        )
                    
                    # Physics configuration
                    net.set_options("""
                    var options = {
                      "physics": {
                        "forceAtlas2Based": {
                          "gravitationalConstant": -100,
                          "centralGravity": 0.01,
                          "springLength": 200,
                          "springConstant": 0.08
                        },
                        "minVelocity": 0.75,
                        "solver": "forceAtlas2Based"
                      },
                      "edges": {
                        "smooth": {
                          "type": "continuous"
                        }
                      }
                    }
                    """)
                    
                    # Save and display
                    path = os.path.join(tempfile.gettempdir(), 'graph.html')
                    net.save_graph(path)
                    
                    # Read HTML and render in Streamlit
                    with open(path, 'r', encoding='utf-8') as f:
                        html_string = f.read()
                    
                    import streamlit.components.v1 as components
                    components.html(html_string, height=620)
                    
            else:
                st.error("Failed to fetch graph data.")
        except Exception as e:
            st.error(f"Error rendering graph: {e}")
