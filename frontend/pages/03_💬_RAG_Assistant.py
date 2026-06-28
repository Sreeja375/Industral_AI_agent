import streamlit as st
import requests
import os
import time

st.set_page_config(page_title="RAG Assistant", page_icon="💬", layout="wide")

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
    /* Chat bubbles */
    .chat-user {
        background: rgba(59,130,246,0.2);
        border: 1px solid rgba(59,130,246,0.4);
        padding: 15px;
        border-radius: 15px 15px 0 15px;
        margin-bottom: 15px;
        margin-left: 20%;
    }
    .chat-bot {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.1);
        padding: 15px;
        border-radius: 15px 15px 15px 0;
        margin-bottom: 15px;
        margin-right: 10%;
    }
    .source-box {
        background: rgba(0,0,0,0.3);
        border-left: 3px solid #60a5fa;
        padding: 10px;
        margin-top: 10px;
        font-size: 0.85rem;
        border-radius: 0 5px 5px 0;
    }
    .confidence-badge {
        display: inline-block;
        padding: 2px 8px;
        border-radius: 10px;
        font-size: 0.75rem;
        font-weight: 600;
        margin-top: 10px;
    }
    .conf-high { background: rgba(52,211,153,0.2); color: #34d399; }
    .conf-med { background: rgba(251,191,36,0.2); color: #fbbf24; }
    .conf-low { background: rgba(239,68,68,0.2); color: #ef4444; }
</style>
""", unsafe_allow_html=True)

st.title("💬 Industrial RAG Assistant")
st.markdown("Ask technical questions about your equipment, maintenance procedures, and compliance standards.")

# Initialize session state for chat history
if "messages" not in st.session_state:
    st.session_state.messages = []
if "session_id" not in st.session_state:
    st.session_state.session_id = None

# Sidebar: Suggested Questions & Settings
with st.sidebar:
    st.markdown("### Settings")
    top_k = st.slider("Retrieval Context (Top K)", 1, 10, 5)
    
    st.markdown("### Suggested Questions")
    try:
        res = requests.get(f"{API_BASE}/api/v1/rag/suggested-questions", timeout=2)
        if res.status_code == 200:
            questions = res.json().get("questions", [])
            for q in questions[:5]:
                if st.button(q, use_container_width=True):
                    st.session_state.preset_question = q
    except Exception:
        pass
        
    if st.button("Clear Chat History", type="primary", use_container_width=True):
        st.session_state.messages = []
        st.session_state.session_id = None
        st.rerun()

# Display chat history
for msg in st.session_state.messages:
    if msg["role"] == "user":
        st.markdown(f'<div class="chat-user">👤 <b>You:</b><br>{msg["content"]}</div>', unsafe_allow_html=True)
    else:
        st.markdown(f'<div class="chat-bot">🤖 <b>IndustrialBrain AI:</b><br>{msg["content"]}</div>', unsafe_allow_html=True)
        
        # Display sources if available
        if "sources" in msg and msg["sources"]:
            with st.expander(f"📚 Sources ({len(msg['sources'])})"):
                for idx, src in enumerate(msg["sources"], 1):
                    page = f" (Page {src['page_number']})" if src.get('page_number') else ""
                    st.markdown(f"""
                    <div class="source-box">
                        <b>[{idx}] {src['document_name']}{page}</b><br>
                        <i style="color: rgba(255,255,255,0.7)">"{src['chunk_content']}"</i>
                        <div style="font-size: 0.7rem; color: #60a5fa; margin-top: 5px;">Relevance Score: {src['relevance_score']}</div>
                    </div>
                    """, unsafe_allow_html=True)
        
        # Display confidence and latency
        if "confidence" in msg:
            conf = msg["confidence"]
            conf_class = "conf-high" if conf > 0.7 else "conf-med" if conf > 0.4 else "conf-low"
            latency = msg.get("latency", 0)
            
            st.markdown(f"""
            <div style="display: flex; gap: 10px; align-items: center; justify-content: flex-end; margin-top: -10px; margin-bottom: 20px; padding-right: 10%;">
                <span style="font-size: 0.75rem; color: rgba(255,255,255,0.5);">⏱️ {latency}ms</span>
                <span class="confidence-badge {conf_class}">Confidence: {conf:.2f}</span>
            </div>
            """, unsafe_allow_html=True)

# Chat Input
prompt = st.chat_input("Ask a question about your industrial documents...")

# Handle preset question click
if "preset_question" in st.session_state:
    prompt = st.session_state.preset_question
    del st.session_state.preset_question

if prompt:
    # Add user message
    st.session_state.messages.append({"role": "user", "content": prompt})
    st.markdown(f'<div class="chat-user">👤 <b>You:</b><br>{prompt}</div>', unsafe_allow_html=True)
    
    # Generate response
    with st.spinner("Analyzing documents & generating answer..."):
        try:
            payload = {
                "question": prompt,
                "top_k": top_k
            }
            if st.session_state.session_id:
                payload["session_id"] = st.session_state.session_id
                
            res = requests.post(f"{API_BASE}/api/v1/rag/query", json=payload)
            
            if res.status_code == 200:
                data = res.json()
                
                # Save session ID for context
                st.session_state.session_id = data.get("session_id")
                
                bot_msg = {
                    "role": "assistant",
                    "content": data["answer"],
                    "sources": data.get("sources", []),
                    "confidence": data.get("confidence_score", 0.0),
                    "latency": data.get("latency_ms", 0)
                }
                
                st.session_state.messages.append(bot_msg)
                st.rerun()
            else:
                st.error(f"Error: {res.json().get('detail', 'Unknown API Error')}")
                st.session_state.messages.pop() # Remove failed user message
        except Exception as e:
            st.error(f"Failed to connect to AI Service: {e}")
            st.session_state.messages.pop()
