# Job Matcher

A self-hosted resume and job description matcher. It uses deterministic rules and runs without an API key.

## Setup and run

Requires Python 3.11 or newer.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000>. The app creates `data/job_matcher.sqlite3` at startup. The `data/` directory is gitignored. Resume text is stored in SQLite; uploaded binary files are not retained.

Run tests with `.venv/bin/pytest -q`. The app does not need `OPENAI_API_KEY`; `.env.example` documents the optional setting. Qualitative LLM refinement is deliberately omitted.

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Single-page interface |
| GET | `/api/health` | Returns `{ "ok": true }` |
| POST | `/api/resume` | Multipart `file` upload, PDF, DOCX, TXT, or MD, up to 5 MB. Returns resume ID, filename, character count, and preview. |
| POST | `/api/analyze` | JSON `{ "resume_id": 1, "job_text": "..." }` or `{ "resume_id": 1, "job_url": "https://..." }`. Exactly one job source is required. Returns a saved analysis with its full score result. |
| GET | `/api/analyses?limit=20` | Recent saved analyses, newest first. Limit is capped at 100. |

## Scoring

The weighted score combines must-have skills (35%), nice-to-have skills (15%), experience and seniority (20%), domain fit (15%), and education and certifications (15%). Skill synonyms and word boundaries are defined in `app/extract.py`. Years are inferred from resume date ranges, explicit experience statements, or graduation year. The result includes matched and missing skills, detected years, gaps, and concrete suggestions. The same inputs always give the same score.

## Job site limitation

Some job boards block automated fetches or serve pages without a usable description. The API then returns HTTP 422 with `error: "blocked"`, a message, and the hint `paste the job description instead`. The UI opens and focuses the paste box. LinkedIn will usually need manual paste. The app never invents a job description.
