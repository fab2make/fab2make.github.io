# Fab2Make — app

A maker-facing collection of HCI personal-fabrication research: AI search, paper
Q&A, AI summaries, Brainstorm, collections, and community features over the
[fab2make-data](https://github.com/fab2make/fab2make-data) dataset (331 papers,
SIGCHI/SIGGRAPH venues 2015–2025).

**Live:** https://fab2make.github.io/ · **Dataset/media:** https://fab2make.github.io/fab2make-data/

```
fab2make.github.io/            ← this repo
├── frontend/      React + Vite                    → GitHub Pages (https://fab2make.github.io/)
├── backend/       Django REST API                 → Google Cloud Run
│   ├── papers/    Paper + PaperChunk (pgvector), search, sync_papers command
│   ├── chat/      Agent Chat, AI Summary, Assistant, Brainstorm
│   ├── users/     profiles, saved papers, blog presets
│   └── prompts/
├── pipeline/      add / redo / remove / embed papers (writes to the data repo only)
├── .github/workflows/  deploy-pages.yml · health-check.yml
├── docker-compose.yml  local Postgres + pgvector (development only)
└── fab2make            pipeline CLI

fab2make-data/                 ← dataset repo (check out next to this one as ../data)
├── papers/<id>/   paper.json · chunks.json · embeddings.npy · images/ · paper.pdf* · fulltext.txt*
└── .github/workflows/  pages.yml (publish media) · sync-db.yml (sync to Neon)
                                               * Creative-Commons-licensed papers only
```

## How data flows

```
paper (DOI/PDF/HTML) ──./fab2make add──► fab2make-data/papers/<id>/ ──git push──► fab2make-data on GitHub
                                                                                     ├─ pages.yml   ─► https://fab2make.github.io/fab2make-data/papers/<id>/{images,paper.pdf}
                                                                                     └─ sync-db.yml ─► Neon: papers + pgvector chunks
React app (fab2make.github.io) ──► Cloud Run API ──► Neon         (image/PDF URLs = MEDIA_BASE_URL/papers/<id>/…)
```

**The data repo is the source of truth.** The pipeline never writes to the
database; `manage.py sync_papers` makes the database match the data repo. It reads
embeddings from the repo, so it never calls OpenAI.

| You want to… | Do this |
|---|---|
| **Add** a paper | `./fab2make add 10.1145/xxxx.yyyy` → review → PR in `../data` |
| **Redo** a paper | rerun `./fab2make add …` → PR. Sync replaces its row + vectors. |
| **Undo** an addition | `git revert <commit>` (or `./fab2make remove <id>`) in `../data` → PR. Sync deletes its row + vectors. |
| **Rebuild** the DB | run the data repo's *Sync database* workflow with `mode=full` (or `./fab2make sync --full`) |

The data repo's `main` is protected: changes go through a pull request
(`git switch -c add-<id> && git push -u origin HEAD && gh pr create`). Merging the PR triggers
the database sync and the media publish.

## Local development

```bash
git clone git@github.com:fab2make/fab2make.github.io.git app
git clone git@github.com:fab2make/fab2make-data.git data
cd app
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r backend/requirements.txt -r pipeline/requirements.txt
cp .env.example .env                           # fill in OPENAI_API_KEY, SECRET_KEY
(cd frontend && npm ci && cp .env.example .env.local)

# DATABASE_URL in .env = the Neon dev branch (or: docker compose up -d db, for offline work)
.venv/bin/python backend/manage.py migrate
./fab2make sync                                # load ../data into the DB
.venv/bin/python backend/manage.py runserver   # API http://127.0.0.1:8000  (docs: /api/docs/)
(cd frontend && npm run dev)                   # app http://localhost:5173 (serves ../data at /media)
```

Docker is only for an optional offline database. Production uses Neon + Cloud Run + GitHub Pages.

## Pipeline

```bash
./fab2make add 10.1145/3544548.3580692                # DOI (or https://doi.org/…, https://dl.acm.org/doi/…)
./fab2make add paper.pdf --doi 10.1145/…              # use a PDF you already have
./fab2make add 10.1145/… --html-url <page>            # figures from a web page (ACM / arXiv HTML)
./fab2make add 10.1145/… --html-file saved.html       # …or a saved copy of it
./fab2make add 10.1145/… --figures-dir my_figs/       # …or images you curated (Figure_1.png, …)
./fab2make add 10.1145/… --reuse-llm                  # redo without paying for LLM steps again
./fab2make add 10.1145/… --commit                     # also git-commit in the data repo
./fab2make embed                                      # embed papers whose embeddings are missing/stale
./fab2make attach-pdfs <dir-of-id.pdf>                # compress + add PDFs for CC papers
./fab2make remove <id> --commit
./fab2make list | validate
./fab2make sync [--dry-run|--full|--paper ID]
```

`add` runs these steps (mirroring how the original 331 papers were built; see `../archive/`):

1. Bibliographic data from Crossref (the 2025 build used ACM's XML export); abstract and CCS concepts fall back to the PDF text.
2. PDF: `--pdf`, or downloaded from ACM. A browser fallback handles ACM's Cloudflare; run `pip install playwright && playwright install chromium` to enable it.
3. Full text, plus the pictorial check (landscape first page).
4. Structured metadata: `OPENAI_MODEL_METADATA` over the PDF, using `pipeline/prompts/metadata_prompt.txt`.
5. Figures: `--figures-dir`, then the HTML page, then the pictorial first page, then caption-based cropping from the PDF (review the crops), saved as WebP ≤1600 px.
6. Teaser, gallery and figure links.
7. Video: YouTube Data API, optional, needs `YOUTUBE_API_KEY`.
8. Distilled summary for Brainstorm (`OPENAI_MODEL_DISTILL`).
9. Write `papers/<id>/`. CC-licensed papers also get `paper.pdf`, compressed about 20× by Ghostscript (images to 150 dpi, text kept), and `fulltext.txt`.
10. `chunks.json` + `embeddings.npy` (`text-embedding-3-small`, 4 chunk types: summary, application, reusable technique, inspirational takeaway).

## Deployment

| Piece | Where | Config |
|---|---|---|
| Frontend | GitHub Pages, https://fab2make.github.io/ | repo variable `VITE_API_BASE_URL` |
| API | Cloud Run `fab2make-api`, project `fab2make`, `us-west1`, https://fab2make-api-641178810969.us-west1.run.app | env vars + Secret Manager (below) |
| Database | Neon project `fab2make`: branch `production` (live) and `dev` (local work) | — |
| Media | GitHub Pages of fab2make-data | — |

### Where the credentials live

| Credential | Stored in | Used by |
|---|---|---|
| OpenAI key **fab2make-backend** | Secret Manager `fab2make-openai` | Cloud Run (`OPENAI_API_KEY`) |
| OpenAI key **fab2make-pipeline** | `app/.env` and GitHub secret `OPENAI_API_KEY` (this repo) | `./fab2make add/embed`, local backend dev |
| Neon production, pooled (`-pooler` host) | Secret Manager `fab2make-database-url` | Cloud Run (`DATABASE_URL`) |
| Neon production, direct | GitHub secret `DATABASE_URL` (fab2make-data repo) | `sync-db.yml`: migrate + sync |
| Neon dev, direct | `app/.env` | local development |
| Django `SECRET_KEY` | Secret Manager `fab2make-secret-key` | Cloud Run |

Cloud Run runs as the service account `fab2make-api@fab2make.iam.gserviceaccount.com`, which
can read only those three secrets. Rotate one with
`printf '%s' NEW | gcloud secrets versions add fab2make-openai --data-file=-`, then redeploy.

**Frontend → GitHub Pages.** Settings → Pages → Source: *GitHub Actions*. `deploy-pages.yml`
builds on every push touching `frontend/` (or run it by hand after changing
`VITE_API_BASE_URL`). Deep links work via a `404.html` copy of the app.

**API → Cloud Run.** First deploy (later deploys only need the first line; settings carry over):
```bash
gcloud run deploy fab2make-api --source backend/ --region us-west1 --project fab2make --quiet \
  --allow-unauthenticated --service-account fab2make-api@fab2make.iam.gserviceaccount.com \
  --env-vars-file run-env.yaml \
  --set-secrets SECRET_KEY=fab2make-secret-key:latest,DATABASE_URL=fab2make-database-url:latest,OPENAI_API_KEY=fab2make-openai:latest \
  --min-instances 0 --max-instances 3 --memory 512Mi --timeout 300
```
with `run-env.yaml`:
```yaml
DEBUG: "False"
ALLOWED_HOSTS: ".run.app"
CORS_ALLOWED_ORIGINS: "https://fab2make.github.io"
CSRF_TRUSTED_ORIGINS: "https://fab2make.github.io"
MEDIA_BASE_URL: "https://fab2make.github.io/fab2make-data"
DAILY_LLM_BUDGET_USD: "2.00"
AI_REQUESTS_PER_IP_PER_HOUR: "40"
NUM_TRUSTED_PROXIES: "1"
```
Change one setting without rebuilding: `gcloud run services update fab2make-api --region us-west1 --update-env-vars DAILY_LLM_BUDGET_USD=5`.
Cloud Run reserves paths ending in `z`, so the health endpoint is `/api/health/`, not `/healthz`.

**Database → Neon.** Migrations run in the data repo's `sync-db.yml` on every push (the first
migration enables `vector`). Cloud Run uses the pooled endpoint; Django turns off server-side
cursors for it automatically.

**Health check.** `health-check.yml` probes the site, the dataset media and the API
(`/api/health/` reports the paper count) every 6 hours.

### AI spend cap

The `aiquota` app limits OpenAI spend in production:

- Every OpenAI call (chat, AI summary, assistant, brainstorm, AI-search query rewrite and
  embedding) goes through `papers/ai.py`, which records tokens and estimated cost per model
  per day in the `aiquota_dailyusage` table. Prices are in `LLM_PRICES_PER_MILLION` in
  `config/settings.py`; add a row when you change models.
- Before each call: once today's total (in `AI_BUDGET_TIMEZONE`, default
  America/Los_Angeles) reaches `DAILY_LLM_BUDGET_USD` (default 2.00), AI endpoints return
  HTTP 429 "AI features have reached today's limit, please try again tomorrow".
- Each client IP gets `AI_REQUESTS_PER_IP_PER_HOUR` (default 40) AI requests per hour.
- Browsing, paper pages and keyword search never call OpenAI and are never limited. AI search
  over the limit falls back to keyword search and shows a notice.
- See usage: `python backend/manage.py ai_usage` (with `DATABASE_URL` pointing at production),
  or Django admin → *AI usage and limits*.

Rough cost per request: AI Summary ≈ $0.05, paper chat ≈ $0.02–0.04 per turn, Assistant ≈ $0.01,
Brainstorm ≈ $0.005 (≈45K input tokens with gpt-6-luna), AI search < $0.001.

### Moving users from the old Render database
Done on 2026-11-29. The Render database no longer existed, so the 8 accounts (admin, a test
user, 6 beta testers) came from the prototype's `local_backup.sql` (2025-08-09). None had
saved papers. For reference, the procedure was: paper primary keys are now stable paper IDs
(`3544548.3580692`) instead of integers, so
```bash
pg_dump --data-only -t auth_user -t authtoken_token -t users_profile -t account_emailaddress "$OLD_DB" > users.sql
psql "$NEON_DB" < users.sql                                   # after migrate
python backend/manage.py remap_saved_papers --old-db-url "$OLD_DB"
```

## Model choices

All model IDs are environment variables. Status per OpenAI's deprecations page (checked 2026-11-29):

| Used for | Old | Status | New default (env var) |
|---|---|---|---|
| Metadata extraction | `o4-mini-2025-04-16` | **shut down 2026-10-23** | `gpt-6.2-sol` (`OPENAI_MODEL_METADATA`) |
| AI Summary | `o4-mini-2025-04-16` | **shut down 2026-10-23** | `gpt-6.1-terra` (`OPENAI_MODEL_SUMMARY`) |
| Paper chat, Assistant | `gpt-4.1-mini-2025-04-14` | shuts down 2027-01-14 | `gpt-6.1-terra` (`OPENAI_MODEL_CHAT`) |
| Query rewrite, Brainstorm | `gpt-4.1-mini-2025-04-14` | shuts down 2027-01-14 | `gpt-6-luna` (`OPENAI_MODEL_FAST`) |
| Distilled summaries | `gpt-4.1-mini-2025-04-14` | shuts down 2027-01-14 | `gpt-6-luna` (`OPENAI_MODEL_DISTILL`) |
| Embeddings | `text-embedding-3-small` | current | unchanged |

Everything uses the Responses API. Brainstorm no longer uses the OpenAI Files API: it
sends all papers' distilled summaries (from the database) inline with the query,
so new papers are included automatically.

## Content and licensing

- What's derived from each paper (metadata, figures summaries, distilled summary,
  embeddings) is generated for all papers from their full text.
- The papers' own content is republished only for the 194 Creative-Commons-licensed
  papers: a compressed `paper.pdf` (format change only, which CC 4.0 §2(a)(4) allows,
  including for ND licenses) and `fulltext.txt`. The viewer shows the license and a
  link to the original.
- Figures are published for all papers, as they were on the old public S3 bucket.
- Author e-mail addresses from the original ACM XML were removed.
