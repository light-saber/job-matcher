# Job Matcher — build spec

A small self-hosted web app: upload a resume, paste a job URL (LinkedIn or any board), get a
job-match score with an explainable breakdown.

## Stack (do not change)

- Python 3.11+, FastAPI + uvicorn, SQLite via stdlib `sqlite3` (no ORM).
- Resume parsing: `pypdf` for PDF, `python-docx` for DOCX, plain text for TXT/MD.
- Job fetching: `httpx` + `beautifulsoup4`. No headless browser.
- Frontend: one static HTML file + one CSS file + one JS file in `app/static/`, served by
  FastAPI at `/`. No build step, no framework, no CDN dependency at runtime except Google
  Fonts (must still look fine if the font fails).
- Tests: `pytest`, covering the scorer and the JD text extractor.

## Layout

```
job-matcher/
  README.md
  requirements.txt
  .env.example
  app/
    main.py          FastAPI app + routes
    db.py            sqlite helpers, schema init
    resume.py        resume file -> plain text
    fetch.py         URL -> job description text (with blocked-site handling)
    score.py         deterministic scoring engine
    extract.py       skill/keyword/entity extraction, shared taxonomy
    static/index.html, styles.css, app.js
  tests/test_score.py, tests/test_extract.py
  data/              (gitignored) sqlite db + uploaded resumes
```

## Functional requirements

1. `POST /api/resume` — multipart upload (`file`), accepts pdf/docx/txt/md, max 5 MB.
   Returns `{resume_id, filename, chars, preview}`. Store extracted text in sqlite; keep the
   uploaded file out of git.
2. `POST /api/analyze` — JSON `{resume_id, job_url?, job_text?}`. Exactly one of job_url or
   job_text is required.
   - If `job_url`: fetch, strip nav/scripts, extract the JD body. If the fetch is blocked
     (LinkedIn returns 999/403/429 or the page has no usable text), return HTTP 422 with
     `{error: "blocked", message: "...", hint: "paste the job description instead"}` and let
     the UI fall back to the paste box. Never invent a JD.
   - Score, persist the analysis, return the full result object.
3. `GET /api/analyses?limit=20` — recent analyses for the history list.
4. `GET /api/health` — `{ok: true}`.

## Scoring engine (deterministic, explainable — no LLM required)

Input: resume text, JD text. Output:

```json
{
  "overall": 78,
  "verdict": "strong" | "good" | "stretch" | "weak",
  "dimensions": [
    {"key": "must_have_skills", "label": "Must-have skills", "score": 82, "weight": 0.35},
    {"key": "nice_to_have_skills", "label": "Nice-to-have skills", "score": 70, "weight": 0.15},
    {"key": "experience", "label": "Experience and seniority", "score": 85, "weight": 0.2},
    {"key": "domain", "label": "Domain fit", "score": 75, "weight": 0.15},
    {"key": "education", "label": "Education and certifications", "score": 80, "weight": 0.15}
  ],
  "matched": ["sql", "stakeholder management", "a/b testing"],
  "missing": ["kubernetes", "pricing analytics"],
  "years_required": 8,
  "years_detected": 11,
  "top_gaps": ["3 of 8 must-have skills absent", "..."],
  "suggestions": ["...", "..."]
}
```

Rules:
- Weights sum to 1.0 and are returned so the UI can show the math.
- Skill taxonomy lives in `extract.py`: normalise synonyms (e.g. "a/b testing" == "ab testing"
  == "split testing"), match case-insensitively on word boundaries.
- Classify JD requirements into must-have (under "requirements", "must have", "you have",
  bullet lines with "required") versus nice-to-have ("preferred", "bonus", "plus").
- Experience: parse `N+ years` from the JD; parse year ranges and graduation year from the
  resume; score 100 at or above requirement, degrade linearly below it.
- Domain: compare domain keyword buckets (payments, retail, gaming, healthtech, data, infra,
  ai/ml, ads, growth) between JD and resume.
- Education: degree mention, plus certifications.
- `suggestions` are concrete and derived from the actual gaps, not generic advice.
- The same inputs must always produce the same score. Pure function, no randomness, no clock.

## Optional LLM refinement (off by default)

If `OPENAI_API_KEY` is set, `POST /api/analyze` may enrich `suggestions` with a short
qualitative read. It must be additive, wrapped in try/except, and the app must work identically
with no key present. Do not send the resume anywhere unless the key is explicitly configured.

## UI requirements

- Single page. Header: "Job Matcher", subtitle one line.
- Drop zone for resume (drag or click), shows the parsed preview and character count.
- URL field plus a collapsible "or paste the job description" textarea.
- On success: big overall score with verdict colour, five dimension bars with weight labels,
  matched and missing chips, gaps and suggestions lists.
- Blocked-fetch state: clear message plus auto-focus on the paste box.
- Recent analyses list, clickable to revisit.
- Aesthetic bar: calm, modern, high contrast, one accent colour, generous whitespace,
  system font stack fallback, works at 380 px wide and at 1440 px. No emoji in the UI copy.
  Loading states on every async action, and every error surfaces to the user in plain words.
- No em dashes anywhere in UI copy or docs. Use plain hyphens.

## Quality gates before you finish

1. `pytest -q` passes.
2. `uvicorn app.main:app` boots with no key set, and these return sane output:
   - `GET /api/health`
   - `POST /api/resume` with a text resume
   - `POST /api/analyze` with `job_text`
   - `POST /api/analyze` with a blocked `job_url` (expect the 422 shape)
3. `python -c "import app.score"` is import-safe with no env vars.
4. README documents: setup, run, endpoints, scoring weights, the blocked-site limitation,
   and the fact that LinkedIn will usually need manual paste.
4. No secrets, tokens, personal data or absolute paths committed.
