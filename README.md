# RePlay AI — Turn Old Skills into New Opportunities

RePlay AI helps career returners, laid-off workers, graduates, homemakers, and retirees translate past, informal, or outdated skills into modern remote and Pakistan-relevant income opportunities with a 30-day action plan.
Built for Tech Tarka Hackathon, in partnership with [Dnotifier AI](https://github.com/dnotifier-ai) (@dnotifier-ai) and Major League Hacking.
## Multi-Agent Pipeline Architecture

Each agent is implemented as a dedicated function with its own system prompt and structured JSON output (`response_mime_type="application/json"`), passing context sequentially to the next stage:

```
User Free Text
   │
   ▼
[1. Skill Extractor]        (agents/skill_extractor.py)
   │  Extracts structured skills (name, level, years, category) + summary
   ▼
[2. Opportunity Matcher]    (agents/opportunity_matcher.py)
   │  Calls tool `get_market_demand(role)` -> data/market_demand.json
   │  Maps skills to 5 modern opportunities (Jobs, Freelancing, Small Business, Online Income)
   ▼
[3. Gap Analyzer]           (agents/gap_analyzer.py)
   │  Compares skills against top-matched opportunity (transferable vs. missing skills)
   ├──────────────────────────────────────┐
   ▼                                      ▼
[4. Roadmap Planner]               [5. Pitch Writer]
(agents/roadmap_planner.py)        (agents/pitch_writer.py)
4-week (30-day) plan +             Headline, resume summary,
free resource types (no URLs)      and 3-line elevator pitch
```

- **Model**: Uses `gemini-3.5-flash-lite` by default via the official `google-genai` SDK (upgraded from `gemini-2.5-flash`, which returned `404 NOT_FOUND` for new keys). Override via `GEMINI_MODEL`.
- **Tool Calling**: Agent 2 uses Gemini automatic function calling (`get_market_demand(role)`) backed by `data/market_demand.json`.

## Project Structure

```
replay-ai/
├── app.py                      # Flask server & API routes
├── hello_gemini.py             # Minimal Gemini key verification script
├── requirements.txt            # Python dependencies
├── Procfile                    # Gunicorn start command for Render
├── .env.example                # Environment variable template
├── .gitignore                  # Ignores .env, .venv/, __pycache__/
├── data/
│   └── market_demand.json      # Local role demand & income dataset
├── agents/
│   ├── __init__.py
│   ├── gemini_client.py        # Shared Gemini client, JSON parser, retries & error mapping
│   ├── tools.py                # get_market_demand(role) lookup tool
│   ├── skill_extractor.py      # Agent 1
│   ├── opportunity_matcher.py  # Agent 2
│   ├── gap_analyzer.py         # Agent 3
│   ├── roadmap_planner.py      # Agent 4
│   ├── pitch_writer.py         # Agent 5
│   └── pipeline.py             # End-to-end 5-agent orchestrator
├── templates/
│   └── index.html              # Single-page responsive UI
└── static/
    ├── style.css
    └── app.js
```

## API Endpoints

- `GET /` — Single-page web UI
- `GET /health` — Health check (`{"status": "ok", "app": "RePlay AI"}`)
- `POST /extract` — Agent 1 (`{"text": "..."}`)
- `POST /match` — Agents 2 & 3 (`{"skills_data": ...}`)
- `POST /plan` — Agents 4 & 5 (`{"skills_data": ..., "opportunity": ..., "gap_analysis": ...}`)
- `POST /run` — Full 5-agent pipeline (`{"text": "..."}`)

## Local Setup & Run

1. Create and activate a virtual environment:

   **Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure your API key:
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set `GEMINI_API_KEY=<your-key>`.

4. Verify your Gemini key (optional):
   ```bash
   python hello_gemini.py
   ```

5. Run the Flask server:
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

## Deploy on Render

1. Push this directory to a GitHub repository (verify `.env` is ignored by `.gitignore`).
2. In Render, click **New + -> Web Service** and connect your repository.
3. Configure the service:
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT --timeout 120` (also defined in `Procfile`)
4. Under **Environment Variables**, add:
   - `GEMINI_API_KEY` = your Google AI Studio Gemini API key
   - `GEMINI_MODEL` = `gemini-3.5-flash-lite` (optional)
5. Click **Create Web Service**. Once live, Render will verify `/health` and serve the app over HTTPS.
