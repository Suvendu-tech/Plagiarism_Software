# VeriText — Plagiarism Detection Platform

Production-style local stack for document upload, web similarity search, semantic matching (Sentence Transformers), internal corpus matching, **AI-generated text scoring**, and PDF export. Frontend is **React + Vite + Tailwind**; backend is **Flask + JWT + SQLite** (PostgreSQL-ready via `DATABASE_URL`).

## Architecture

| Layer | Role |
|--------|------|
| **Flask API** | Auth, uploads, async jobs, reports, PDF export, rate limiting |
| **`database.py`** | Users, documents, reports, search cache, job status |
| **`text_extractor.py`** | PDF (pdfminer / PyPDF2), DOCX, TXT; sentence segmentation (spaCy → NLTK → regex) |
| **`web_search.py`** | DuckDuckGo search (no API key), fetch top pages, BeautifulSoup text extraction |
| **`plagiarism_engine.py`** | TF-IDF + cosine, n-grams, Sentence Transformers, web + internal matching |
| **`ai_detector.py`** | HuggingFace RoBERTa detector (`Hello-SimpleAI/chatgpt-detector-roberta`) with heuristic fallback |
| **`processing.py`** | Full pipeline + progress updates |
| **`tasks.py` + `celery_app.py`** | Optional Celery workers (Redis) |
| **React (web)** | Dashboard, drag-drop upload, charts (Recharts), heatmap, Lucide icons, checker stepper |
| **Expo (mobile)** | Login, document picker, upload, job progress, metrics, PDF share (Ionicons) |

## Folder layout

```
plagiarism-detector/
├── mobile/
│   ├── App.js
│   ├── app.json
│   ├── package.json
│   └── src/
├── backend/
│   ├── app.py
│   ├── plagiarism_engine.py
│   ├── ai_detector.py
│   ├── web_search.py
│   ├── text_extractor.py
│   ├── processing.py
│   ├── database.py
│   ├── report_pdf.py
│   ├── celery_app.py
│   ├── tasks.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   ├── index.html
│   └── package.json
├── uploads/
├── reports/
├── sample_docs/
└── README.md
```

## Prerequisites

- Python 3.10+ (3.11 recommended). If `pip` is missing: `python -m ensurepip --upgrade`
- Node.js 18+
- Optional: **Redis** for Celery background workers
- Optional: **spaCy** English model `en_core_web_sm` (better sentence segmentation)
- First run will download **Sentence Transformers** and **AI detector** weights (network required)

## Backend setup

```powershell
cd plagiarism-detector\backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On Windows, if PyTorch CPU wheels fail to install, use the official CPU index:

```powershell
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

Download spaCy model (recommended):

```powershell
python -m spacy download en_core_web_sm
```

Download NLTK punkt (used if spaCy is missing):

```python
python -c "import nltk; nltk.download('punkt')"
```

### Environment (optional)

Create `backend\.env` (or export variables):

| Variable | Purpose |
|----------|---------|
| `SECRET_KEY` | Flask session secret |
| `JWT_SECRET_KEY` | JWT signing |
| `DATABASE_URL` | Default `sqlite:///plagiarism.db` in project root |
| `PORT` | API port (default `5000`) |
| `CORS_ORIGINS` | Comma-separated browser origins (default includes Vite + Metro) |
| `USE_CELERY` | `true` to enqueue jobs on Redis (requires worker) |
| `CELERY_BROKER_URL` | `redis://localhost:6379/0` |

### Run API (default: threaded background jobs)

```powershell
cd plagiarism-detector\backend
python app.py
```

API listens on `http://127.0.0.1:5000`.

### Optional: Celery + Redis

Terminal 1: Redis (or Docker `redis`).  
Terminal 2:

```powershell
set USE_CELERY=true
set CELERY_BROKER_URL=redis://localhost:6379/0
python app.py
```

Terminal 3:

```powershell
cd plagiarism-detector\backend
celery -A celery_app worker --loglevel=info
```

## Frontend setup

```powershell
cd plagiarism-detector\frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The Vite dev server proxies API routes to the Flask backend on port 5000.

To call the API from another host, set `VITE_API_URL` in `frontend/.env` (e.g. `http://192.168.1.10:5000`).

## Mobile app (Expo / React Native)

The `mobile/` folder is a **VeriText** client for iOS and Android (Expo SDK 52).

```powershell
cd plagiarism-detector\mobile
npm install
npx expo install
npm start
```

Then scan the QR code with **Expo Go**, or press `a` / `i` for an emulator.

**API URL**

- **Android emulator:** defaults to `http://10.0.2.2:5000` (maps to your PC’s localhost).
- **iOS simulator:** defaults to `http://127.0.0.1:5000`.
- **Physical device:** set your computer’s LAN IP in `mobile/app.json` → `expo.extra.apiUrl`, or create `mobile/.env` with `EXPO_PUBLIC_API_URL=http://192.168.x.x:5000`.

Ensure the Flask API is listening on `0.0.0.0:5000` and that the phone and PC are on the same network.

**CORS** applies to browsers only; native apps call the API directly.

## API (summary)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/register` | No | Sign up |
| POST | `/auth/login` | No | JWT access token |
| POST | `/upload` | JWT | Multipart file upload |
| POST | `/upload-text` | JWT | JSON `{ "text": "...", "title": "optional" }` — paste for comparison |
| POST | `/check-plagiarism` | JWT | `{ "document_id": N }` → `{ job_id }` |
| GET | `/job/<job_id>` | JWT | Progress polling |
| GET | `/report/<id>` | JWT | Full JSON report |
| GET | `/history` | JWT | Document history |
| GET | `/export-report/<id>` | JWT | PDF download |

## Sample document

See `sample_docs/sample_research_snippet.txt` for a quick upload test.

## Notes

- **Web search** uses DuckDuckGo; results are cached in SQLite (`search_cache`) to reduce repeated queries.
- **Rate limits** are applied globally (Flask-Limiter); tune in `app.py` for production.
- **Plagiarism %** is derived from sampled sentences flagged against web sources; internal matches add a boost to the headline score.
- **Legal / ethical**: Automated scraping and search may be subject to site terms and local law; use only on systems you control and for research.

## License

This project is provided as-is for educational and development purposes.
