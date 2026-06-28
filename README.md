# IndustrialBrain AI

AI for Industrial Knowledge Intelligence: Unified Asset & Operations Brain.

A production-ready AI platform for the ET AI Hackathon 2026. IndustrialBrain ingests industrial documents (PDFs, SOPs, maintenance reports), builds a Neo4j knowledge graph, and provides an intelligent conversational assistant with automated compliance auditing and predictive maintenance features.

## 🚀 Features

- **Universal Document Ingestion**: Upload PDFs, Word, Excel, and images. Automatically applies Tesseract OCR for scanned documents. Semantic chunking preserves context.
- **Automated Knowledge Graph**: Uses Google Gemini to extract entities (Equipment, Failures, Maintenance Events, Regulations, Personnel) and builds a Neo4j graph.
- **RAG Assistant**: Ask complex questions about your operations. Provides grounded answers with source document citations and confidence scores using FAISS/ChromaDB.
- **Maintenance Intelligence**: AI analyzes historical records to predict failures, perform Root Cause Analysis (5-Whys), and generate maintenance recommendations.
- **Compliance Auditing**: Automatically checks uploaded documents against regulations (Factory Act, OISD, ISO 9001, ISO 45001) and generates a gap analysis.
- **Dashboard & Analytics**: Real-time visualization of equipment risk, failure trends, and compliance readiness using Streamlit and Plotly.

## 🛠️ Technology Stack

- **Frontend**: Streamlit, Plotly, PyVis
- **Backend**: FastAPI, SQLAlchemy, Pydantic
- **AI/LLM**: Google Gemini 1.5 Pro, LangChain, LlamaIndex
- **Embeddings**: Sentence-Transformers (all-MiniLM-L6-v2)
- **Vector Store**: FAISS / ChromaDB
- **Knowledge Graph**: Neo4j
- **Document Processing**: PyMuPDF, python-docx, Tesseract OCR
- **Database**: SQLite

## 📁 Project Structure

The project follows a modular, clean architecture:
- `backend/`: FastAPI application, AI agents, document processing pipeline, and database models.
- `frontend/`: Streamlit multipage application.
- `data/`: Storage for uploads, SQLite database, FAISS index, and sample data generator.
- `scripts/`: Initialization scripts for Neo4j and SQLite.

## ⚙️ Installation & Setup (Local)

1. **Clone the repository and install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Set up Environment Variables:**
   Copy `.env.example` to `.env` and configure your API keys:
   ```bash
   cp .env.example .env
   ```
   *Make sure to add your `GOOGLE_API_KEY`.*

3. **Install Tesseract OCR (Optional but recommended):**
   - Windows: Download from UB-Mannheim and set the path in `.env` (`TESSERACT_CMD`).
   - Linux: `sudo apt-get install tesseract-ocr`
   - Mac: `brew install tesseract`

4. **Start Neo4j (using Docker):**
   ```bash
   docker run -d --name neo4j -p 7474:7474 -p 7687:7687 -e NEO4J_AUTH=neo4j/industrialbrain123 neo4j:5.20.0
   ```

5. **Initialize Databases:**
   ```bash
   python scripts/setup_db.py
   python scripts/setup_neo4j.py
   ```

6. **Generate Sample Data:**
   ```bash
   python data/sample_data/generate_sample_data.py
   ```

7. **Start the Backend:**
   ```bash
   python -m uvicorn backend.main:app --reload
   ```

8. **Start the Frontend (in a new terminal):**
   ```bash
   streamlit run frontend/app.py
   ```

## 🐳 Docker Deployment

You can deploy the entire stack using Docker Compose:

```bash
docker-compose up -d --build
```
- Frontend: http://localhost:8501
- Backend API Docs: http://localhost:8000/docs
- Neo4j Browser: http://localhost:7474

## 🏆 Hackathon Judging Criteria Addressed

- **Innovation**: Multi-agent architecture combining RAG, Knowledge Graphs, and Predictive Maintenance.
- **Business Impact**: Directly reduces downtime, improves safety compliance, and preserves institutional knowledge.
- **Technical Excellence**: Clean architecture, asynchronous processing, robust error handling, and graceful degradation (works even if Neo4j is offline).
- **Scalability**: Decoupled microservices architecture, Docker-ready, background task processing for heavy documents.
- **User Experience**: Premium dark-mode glassmorphism UI, interactive charts, and clear citations.
