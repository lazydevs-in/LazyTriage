# LazyTriage

lazybot triages GitHub issues. It predicts type and severity, suggests a team, flags likely duplicates, and holds unsure issues for a person. Sign-in is GitHub through Neon Auth. The database is Neon Postgres. After sign-in, a person picks a repository they admin, confirms, and GitHub asks them to install the app on that repository. Existing issues are triaged, and new ones keep arriving on the webhook.

## Why this project

- The webhook checks `X-Hub-Signature-256` and does not require a session, so GitHub can deliver events on its own.
- Access is an installation, not an allow-list. The webhook accepts a repository only when the GitHub App installation is stored. The dashboard shows repositories claimed by the signed-in email. There is no org model.
- `repo_settings.dry_run` starts as true, so a new repo is logged and left untouched on GitHub. With dry run off, the bot posts a type label and, for a bug or a feature request, sets the GitHub issue type. A team name is a comment line when the score is at least `team_min_score`. It is not a label and not an assignee. `docs` and `question` have no GitHub issue type.
- A type prediction below the model's own threshold is stored with `needs_review` and labeled `lazybot:needs-triage` once dry run is off. A maintainer can correct it on the review page or by applying a `lazybot:*` label on GitHub.
- Duplicate search compares the new issue with older issues in the same repo: pgvector cosine distance on a MiniLM embedding, blended with TF-IDF.
- Phase 11 retrain is not built. Startup loads the v1 files in `models/`. Feedback is stored and counted. It does not train a new model.

## Architecture

### Webhook triage

```mermaid
flowchart TD
  gh[GitHub issues webhook] --> smee[smee.io]
  smee --> hook["POST /webhook"]
  hook --> sig{HMAC matches GITHUB_WEBHOOK_SECRET?}
  sig -->|no| deny[401]
  sig -->|yes| repo{repo in installs?}
  repo -->|no| unknown[401 unknown installation]
  repo -->|yes| evt{issues event}
  evt -->|opened, or issue not saved yet| triage[triage_issue]
  evt -->|closed, reopened, edited, labeled| life[apply_lifecycle]
  triage --> save[Save issue, embedding, predictions]
  save --> dry{dry_run?}
  dry -->|yes| log[Event dry_run]
  dry -->|no| act[Labels, issue type, comment]
```

An `installation` or `installation_repositories` event updates `installs` and returns 200. A bad signature and a repository that is not installed both return 401.

`triage_issue` cleans the title and body, classifies type and severity, embeds the text with `all-MiniLM-L6-v2`, routes a team, then searches for duplicates. Team routing checks path rules on the raw title and body first. If none match, it compares the issue embedding with the team descriptions and keeps a team only when the score is at least `team_min_score` (default 0.40).

Labels, when dry run is off:

| Prediction | GitHub label | GitHub issue type |
|---|---|---|
| confident bug | `lazybot:bug` | Bug |
| confident feature request | `lazybot:feature-request` | Feature |
| confident docs | `lazybot:docs` | none |
| confident question | `lazybot:question` | none |
| type below threshold | `lazybot:needs-triage` | none |

The comment, when there is a team or a duplicate, includes the type, the suggested severity, the team line, and up to three related issue numbers. Severity is stored on the issue and written in that comment. It is not a label.

### Dashboard

```mermaid
flowchart LR
  page[Next.js pages] --> rewrite["fallback rewrite /api/*"]
  rewrite --> api[FastAPI]
  api --> session["GET Neon Auth /get-session"]
  session --> db[(Neon Postgres)]
```

`/login` and `/signup` stay on Next.js and each show one Continue with GitHub button. `frontend/app/api/auth/[...path]` handles that traffic, including sign-out. Every other `/api/*` path falls through to `http://127.0.0.1:8000`. A Neon session is accepted only when it has a GitHub account. An email session is rejected, and the page signs that session out. Overview, review, activity, and settings then load repositories whose install row has that email.

Pages behind the session check: `/` overview, `/review`, `/repos`, `/install`, `/setup`, `/models`, `/activity`.

### Data

```mermaid
erDiagram
  ISSUE ||--o{ FEEDBACK : corrections
  ISSUE {
    string repo
    int number
    string pred_type
    string pred_severity
    string pred_team
    bool needs_review
    vector embedding
  }
  FEEDBACK {
    string field
    string predicted
    string corrected
    string source
  }
  REPO_SETTINGS {
    string repo
    bool enabled
    bool dry_run
    float dup_threshold
    float team_min_score
    jsonb teams
    jsonb path_rules
  }
  EVENT {
    string repo
    int issue_number
    string kind
    jsonb detail
  }
  MODEL_VERSION {
    string task
    string version
    bool active
  }
```

`issues.repo` plus `issues.number` is unique. Embeddings are 384-dimensional (`vector` on Postgres). `feedback.source` is `label` when a maintainer changes a `lazybot:*` label on GitHub, or `dashboard` when someone posts a review. `repo_settings` is created the first time a webhook or the repos page touches that repo, with `dry_run` true. There is no `repo_grants` table.

## Tech stack

| Piece | What runs it |
|---|---|
| API | Python 3.12, FastAPI, uvicorn |
| App | Next.js 16, React 19, Tailwind CSS 4 |
| Login | Neon Auth (`@neon/auth`) |
| Database | Neon Postgres, SQLAlchemy, psycopg, pgvector |
| Models | scikit-learn joblib pipelines, sentence-transformers `all-MiniLM-L6-v2`, CPU torch |
| Webhook tunnel | smee.io client to `http://127.0.0.1:8000/webhook` |
| Report | openpyxl download, optional Google Sheet via gspread |
| Tests | pytest, local Postgres from `docker-compose.yml` on port 5434 |

## Getting started

Python 3.12. From the repo root, install the API dependencies the same way CI does (CPU torch first, then the rest):

```bash
python3.12 -m venv backend/.venv
source backend/.venv/bin/activate
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r backend/requirements.txt
```

Copy `backend/.env.example` to `backend/.env`. Put the values in that file yourself. The API reads these names:

| Name | Role |
|---|---|
| `DATABASE_URL` | Neon connection string. Must start with `postgresql+psycopg://`. |
| `NEON_AUTH_BASE_URL` | Neon Auth base URL, `https`, already ending in `/auth`. |
| `GITHUB_WEBHOOK_SECRET` | HMAC secret shared with the GitHub App webhook. |
| `GITHUB_APP_ID` | GitHub App id. The JWT `iss` claim. |
| `GITHUB_APP_PRIVATE_KEY` | PEM path under `backend/`, or the PEM text. Signs the JWT. The install link’s slug is read from GitHub `GET /app` with that JWT. |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | Optional. One service account. Each repo stores its own sheet link. |
| `HF_HUB_OFFLINE` | `1` after the MiniLM model is already cached. |
| `MODELS_DIR` | Optional. Defaults to `models/` at the repo root. |

`frontend/.env.local` needs two names, and nothing else: `NEON_AUTH_BASE_URL` and `NEON_AUTH_COOKIE_SECRET`.

`/ready` also expects these files under `models/`: `type_v1.joblib`, `severity_v1.joblib`, `duplicates_v1.json`, `teams_v1.json`. The json sidecars for the classifiers (`type_v1.json`, `severity_v1.json`) are loaded with the joblib files. `*.joblib` is gitignored, so a fresh clone still needs those two files on disk. Type classes are `bug`, `docs`, `feature_request`, `question`. Severity classes are `high`, `medium`, `low`.

Start the API from `backend/` so `import shared` resolves:

```bash
cd backend
PYTHONPATH=.. uvicorn app.main:app --reload --env-file .env --host 127.0.0.1 --port 8000
```

`GET http://127.0.0.1:8000/ready` returns 200 when Neon answers and the model files are present.

Start the app:

```bash
cd frontend
npm install
npm run dev
```

The dev server is Next.js on port 3000. Continue with GitHub works after the GitHub provider is turned on in the Neon Auth project.

Point the GitHub webhook at a smee.io channel, content type JSON, issue events, secret equal to `GITHUB_WEBHOOK_SECRET`. Forward that channel to the API:

```bash
npx --yes smee-client --url https://smee.io/YOUR_CHANNEL --target http://127.0.0.1:8000/webhook
```

Replace `YOUR_CHANNEL` with the path from the smee channel you created. `backend/scripts/send_event.py` can post one signed delivery at the same URL using the secret in `backend/.env`.

Tests use the compose database, not Neon. `TEST_DATABASE_URL` defaults to `postgresql+psycopg://lazytriage:lazytriage@localhost:5434/lazytriage`.

```bash
docker compose up -d db
cd backend && pytest -q
```

## API

`/webhook` is unauthenticated aside from the HMAC header. A repository that is not in `installs` is rejected with 401. `/health` and `/ready` are open. Every other `/api` route below needs the Neon session cookie.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/health` | Process is up. |
| `GET` | `/ready` | Database reachable and the four model files exist. 503 otherwise. |
| `POST` | `/webhook` | GitHub `ping` and `issues` events. Other events are ignored. |
| `GET` | `/api/me` | Signed-in email. |
| `GET` | `/api/overview` | Issue counts, open, needs review, type mix, corrections, GitHub errors. |
| `GET` | `/api/review` | Open issues that need review. Query: `limit`, `offset`. |
| `POST` | `/api/issues/{owner}/{name}/{number}/review` | Body `{ "type": "<class>" }`. Records dashboard feedback and clears review. |
| `GET` | `/api/repos` | Settings for repositories claimed by the signed-in email. |
| `GET` | `/api/github/repos` | Repositories the GitHub user admins, each with an install link. |
| `POST` | `/api/installs/claim` | Ties an installation id to the signed-in email, then triages up to 30 existing issues on that repo. |
| `GET` | `/api/sheet-account` | Service-account email to share a sheet with. |
| `PATCH` | `/api/repos/{owner}/{name}` | Update `enabled`, `dry_run`, `dup_threshold`, `team_min_score`, `teams`, `path_rules`. |
| `GET` | `/api/models` | Loaded type and severity models, version history, type agreement. |
| `GET` | `/api/activity` | Newest events first. Query: `limit`, `before_id`, `kind`. |
| `GET` | `/api/report.xlsx` | Workbook of the overview, models, issues, and feedback. |
| `POST` | `/api/sheet-sync` | Writes each of your repos into its own linked sheet. 503 when the service account or a link is missing. |

Next.js, not FastAPI, serves `GET`/`POST`/`PUT`/`PATCH`/`DELETE` on `/api/auth/*` (Neon Auth). The sign-out button posts to `/api/auth/sign-out`.

## Project structure

```text
backend/app/          FastAPI: webhook, auth, triage, dashboard, GitHub writes
backend/tests/        pytest, including the webhook and the dashboard
backend/scripts/      send_event.py, a signed local delivery
frontend/app/         Next.js pages: login, signup, overview, review, repos, models, activity
frontend/lib/         Neon Auth server client and the /api fetch helper
shared/               clean_text and team_match, imported by the API
models/               v1 classifier metadata, duplicate config, team config, joblib files locally
data/                 training corpora used to build the v1 models; the API does not read them
docker-compose.yml    pgvector Postgres for tests, plus an optional API image
Dockerfile            API image; local dev uses uvicorn instead
```

## Install flow

Sign in with GitHub. That sign-in replaces any session already in the browser. GitHub returns to `/install` with a session verifier, and `frontend/proxy.ts` exchanges it for the GitHub session cookie before the page asks who is signed in. The next page is one box: a dropdown of repositories you admin, and Confirm. Confirm opens GitHub’s install screen for that repository. GitHub sends the installation webhook, which writes `installs`, and redirects the browser to `/setup`, which stores your email on those rows and triages up to 30 issues already on the repo. New issues still arrive on the webhook. Labels, issue type, and comments use that installation's token. Dry run still skips those writes. A sheet link on the repository page is optional and is not part of connecting. Organizations are not part of this.
