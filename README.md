# 👻 Ghost Driver

> *Your AI co-driver that tells you not just where you're slow — but why, and how to fix it.*

Ghost Driver is an AI-powered racing coach built on **IBM Bob**. Upload your lap telemetry and 
get corner-by-corner coaching feedback in plain English, just like having a professional race 
engineer leaning over the pit wall.

---

## The Problem We're Solving

Professional racing drivers have dedicated engineers who analyze their telemetry after every 
session — comparing braking points, throttle application, and speed traces to find tenths of 
a second. Amateur sim racers and kart drivers have none of that. They stare at raw CSV data 
with no idea what it means.

**Ghost Driver closes that gap.** Upload a telemetry CSV, and IBM Bob reasons through the 
data to give you the same level of targeted, quantified coaching feedback that only pros 
currently have access to.

---

## Our AI / Technical Approach

```
Telemetry CSV
     │
     ▼
 parser.py          ← Load & normalize driver + reference lap data
     │
     ▼
 analyzer.py        ← Interpolate to common distance grid, compute speed/throttle/braking diffs
     │                 Identify top 3 worst zones, compare braking points
     ▼
 coach.py           ← Build structured prompt from diff data → send to IBM Bob API
     │                 IBM Bob reasons over the data and returns natural language feedback
     ▼
 app.py             ← FastAPI endpoints: /analyze (upload CSV) + /followup (multi-turn chat)
```

**IBM Bob** is the core reasoning engine. The telemetry diff is structured into a rich 
prompt that gives Bob full context — lap time delta, speed traces, throttle traces, and 
braking zone comparisons. Bob then produces coaching output like:

> *"You're arriving at the 500m braking zone 8 km/h faster than the reference, but you're 
> not using that speed advantage — you're braking harder (95% vs 88%) and still hitting a 
> lower minimum speed (88 km/h vs 98 km/h). The reference driver trail-brakes into this 
> corner. Your headline cue: start braking 15m later and ease onto the brakes progressively 
> rather than stabbing them."*

**Additional IBM technologies used:**
- **Docling** — for ingesting PDF track maps and setup sheets (optional extension)
- **LangFlow** — for orchestrating multi-session coaching pipelines

---

## Why This Matters in the Context of Racing

Lap time improvement is a data problem. The bottleneck has never been the data — modern 
sim titles and affordable kart data loggers generate rich telemetry. The bottleneck is 
**interpretation**: turning numbers into decisions.

IBM Bob solves this by acting as the interpreter. Ghost Driver makes elite-level coaching 
accessible to any driver with a data file — democratizing a skill gap that has historically 
only been bridgeable with money and connections.

---

## Quick Start

### 1. Clone and install

```bash
git clone https://github.com/mototown/ghostdriver.git
cd ghostdriver
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure IBM Bob

```bash
cp .env.example .env
# Edit .env and add your BOB_API_KEY
```

### 3. Run the API server

```bash
cd src
uvicorn app:app --reload --port 8000
```

### 4. Analyze a lap

```bash
# Download the sample telemetry CSV
curl http://localhost:8000/sample -o my_lap.csv

# Upload it for coaching feedback
curl -X POST http://localhost:8000/analyze \
  -F "file=@my_lap.csv" \
  -F "driver_name=Alex"
```

### 5. Ask follow-up questions

```bash
curl -X POST http://localhost:8000/followup \
  -H "Content-Type: application/json" \
  -d '{"session_id": "YOUR_SESSION_ID", "question": "How do I improve my trail braking?"}'
```

---

## API Reference

| Endpoint | Method | Description |
|---|---|---|
| `/analyze` | POST | Upload telemetry CSV → get IBM Bob coaching feedback |
| `/followup` | POST | Ask a follow-up question in an existing coaching session |
| `/sample` | GET | Download the sample telemetry CSV |
| `/health` | GET | Health check |

Interactive docs available at `http://localhost:8000/docs` when the server is running.

---

## Telemetry CSV Format

Your CSV must contain a `driver` lap and a `reference` lap. The `lap` column distinguishes them.

| Column | Type | Description |
|---|---|---|
| `lap` | string | `driver` or `reference` |
| `distance_m` | float | Distance from lap start in meters |
| `speed_kmh` | float | Vehicle speed |
| `throttle_pct` | float | Throttle position 0–100 |
| `brake_pct` | float | Brake pressure 0–100 |
| `gear` | int | Current gear |
| `steering_deg` | float | Steering angle in degrees |
| `time_s` | float | Elapsed lap time in seconds |

Compatible sources: **iRacing**, **Assetto Corsa / ACC**, **rFactor 2**, **AiM/Race Technology kart loggers**, **FastF1** (F1 open data).

---

## Project Structure

```
ghostdriver/
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── data/
│   └── sample_telemetry.csv    # Sample lap for demo
├── src/
│   ├── parser.py               # CSV ingestion & normalization
│   ├── analyzer.py             # Lap diff & braking zone analysis
│   ├── coach.py                # IBM Bob prompt builder & API client
│   └── app.py                  # FastAPI web server
└── notebooks/
    └── demo.ipynb              # Interactive Jupyter demo
```

---

## Built With

- **[IBM Bob](https://www.ibm.com/)** — AI reasoning core (required)
- **[Docling](https://github.com/DS4SD/docling)** — Document ingestion for track maps / setup sheets
- **FastAPI** — REST API
- **pandas / numpy** — Telemetry data processing
- **FastF1** — F1 open telemetry data access

---

## Team

Built for the **IBM Bob AI Builders Challenge** (July–August 2026).

---

## License

MIT
