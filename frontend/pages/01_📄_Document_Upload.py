import streamlit as st
import requests
import pandas as pd
from datetime import datetime
import os

st.set_page_config(page_title="Document Upload", page_icon="📄", layout="wide")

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
    /* Style file uploader */
    [data-testid="stFileUploadDropzone"] {
        background-color: rgba(255,255,255,0.05);
        border: 2px dashed rgba(96,165,250,0.5);
        border-radius: 12px;
        padding: 40px;
    }
    [data-testid="stFileUploadDropzone"]:hover {
        background-color: rgba(255,255,255,0.08);
        border-color: #60a5fa;
    }
    .status-pill {
        display: inline-block;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    .status-indexed { background: rgba(52,211,153,0.2); color: #34d399; border: 1px solid #34d399; }
    .status-processing { background: rgba(251,191,36,0.2); color: #fbbf24; border: 1px solid #fbbf24; }
    .status-failed { background: rgba(239,68,68,0.2); color: #ef4444; border: 1px solid #ef4444; }
    .status-pending { background: rgba(156,163,175,0.2); color: #9ca3af; border: 1px solid #9ca3af; }
</style>
""", unsafe_allow_html=True)

st.title("📄 Universal Document Upload")
st.markdown("Upload industrial documents (PDF, DOCX, Excel, Images) for AI ingestion. Scanned documents will be automatically OCR processed.")

col1, col2 = st.columns([1, 1.5])

with col1:
    st.subheader("Upload New Document")
    with st.form("upload_form", clear_on_submit=True):
        uploaded_file = st.file_uploader("Select File", type=["pdf", "docx", "doc", "xlsx", "xls", "csv", "txt", "png", "jpg", "jpeg"])
        
        doc_type = st.selectbox(
            "Document Type",
            ["General", "SOP", "Maintenance Report", "Inspection Record", "Engineering Manual", "Compliance Document"]
        )
        
        equipment_id = st.text_input("Related Equipment ID (Optional)", placeholder="e.g. P101, Boiler-3")
        
        submit_btn = st.form_submit_button("Upload and Process 🚀", use_container_width=True)

        if submit_btn:
            if uploaded_file is None:
                st.error("Please select a file to upload.")
            else:
                with st.spinner(f"Uploading {uploaded_file.name}..."):
                    try:
                        files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                        data = {"doc_type": doc_type}
                        if equipment_id:
                            data["equipment_id"] = equipment_id
                            
                        response = requests.post(
                            f"{API_BASE}/api/v1/documents/upload",
                            files=files,
                            data=data,
                            timeout=30
                        )
                        
                        if response.status_code == 201:
                            st.success(f"Successfully uploaded {uploaded_file.name}. Processing started in background.")
                            st.rerun()
                        else:
                            st.error(f"Upload failed: {response.json().get('detail', 'Unknown error')}")
                    except Exception as e:
                        st.error(f"Connection error: {e}")

with col2:
    st.subheader("Document Repository")
    
    # Fetch documents
    try:
        response = requests.get(f"{API_BASE}/api/v1/documents/?limit=100")
        if response.status_code == 200:
            docs = response.json().get("documents", [])
            
            if not docs:
                st.info("No documents uploaded yet.")
            else:
                # Convert to dataframe for display
                df_data = []
                for d in docs:
                    status_class = f"status-{d['status']}"
                    status_html = f'<span class="status-pill {status_class}">{d["status"].upper()}</span>'
                    
                    df_data.append({
                        "ID": d["id"],
                        "Filename": d["original_filename"],
                        "Type": d["doc_type"],
                        "Status": status_html,
                        "Chunks": d["chunk_count"],
                        "Entities": d["entity_count"],
                        "Uploaded": d["created_at"].split("T")[0]
                    })
                
                df = pd.DataFrame(df_data)
                
                # Render table with HTML
                st.markdown(
                    df.drop(columns=["ID"]).to_html(escape=False, index=False, classes="table table-hover", border=0), 
                    unsafe_allow_html=True
                )
                
                # Actions expander
                with st.expander("Manage Documents"):
                    doc_id_to_manage = st.selectbox("Select Document", options=[d["ID"] for d in df_data], format_func=lambda x: next(d["Filename"] for d in df_data if d["ID"] == x))
                    
                    col_a, col_b = st.columns(2)
                    with col_a:
                        if st.button("🔄 Reprocess", use_container_width=True):
                            res = requests.post(f"{API_BASE}/api/v1/documents/{doc_id_to_manage}/reprocess")
                            if res.status_code == 200:
                                st.success("Reprocessing started.")
                                st.rerun()
                    with col_b:
                        if st.button("🗑️ Delete", type="primary", use_container_width=True):
                            res = requests.delete(f"{API_BASE}/api/v1/documents/{doc_id_to_manage}")
                            if res.status_code == 200:
                                st.success("Document deleted.")
                                st.rerun()
        else:
            st.error("Failed to load documents.")
    except Exception:
        st.warning("Could not connect to backend API.")
