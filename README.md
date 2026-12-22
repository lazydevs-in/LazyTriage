<div align="center">
 
# 🤖 LazyTriage
 
### A GitHub App that triages issues with machine learning, and asks a human when it isn't sure.
 
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)
![MiniLM](https://img.shields.io/badge/MiniLM-embeddings-8A2BE2)
![Postgres](https://img.shields.io/badge/Neon_Postgres-pgvector-4169E1?logo=postgresql&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![GitHub App](https://img.shields.io/badge/GitHub-App-181717?logo=github&logoColor=white)
![Tests](https://img.shields.io/badge/tests-92-brightgreen)
 
</div>
 
---
 
Open-source maintainers spend a lot of time **triaging** issues: *What kind of issue is this? How serious? Who should look at it? Has someone already reported it?*
 
**LazyTriage** (the bot is called [**lazybot**](https://github.com/settings/apps/lazytriage-bot)) answers those four questions automatically, the moment an issue is opened. When the model is **not confident**, it doesn't guess. It puts the issue in a review queue for a person.
 
> **The one idea behind the project:** a good AI system knows when it does *not* know.
> Every prediction carries a confidence score, and the cut-off is **tuned on data** to hit a target accuracy.
 
##  Contents
 
- [ What it does](#-what-it-does)
- [ The big picture](#-the-big-picture)
- [ The ML, explained](#-the-ml-explained) ← **the heart of the project**
- [ Workflow and data flow](#-workflow-and-data-flow)
- [ Architecture](#-architecture)
- [ Safety and security](#-safety-and-security)
- [ Getting started](#-getting-started)
- [ API](#-api)
- [ Project structure](#-project-structure)
- [ Testing and CI](#-testing-and-ci)
- [ Known limitations](#-known-limitations)
 
---
 
##  What it does
 
| | Output | How |
|---|---|---|
| 1 | **Issue type**: `bug` · `feature_request` · `question` · `docs` | TF-IDF + Logistic Regression |
| 2 | **Severity**: `high` · `medium` · `low` (a suggestion) | TF-IDF + Logistic Regression |
| 3 | **Possible duplicates** | MiniLM embeddings + TF-IDF, searched with pgvector |
| 4 | **Suggested team** | Path rules first, then embedding match to team descriptions |
| 5 | **Human review queue** for unsure predictions | Confidence below the model's threshold |
 
Around the models there is a full product:
 
- **GitHub App** install flow. People sign in with GitHub, pick a repo they admin and install lazybot on it.
- **Dashboard** (Next.js) with an overview, review queue, per-repo settings, model info and an activity log.
- **Human feedback** is stored whenever someone corrects the bot, on the dashboard or by changing a `lazybot:*` label on GitHub.
- **Dry run by default.** A new repo is only *logged*. Nothing is written to GitHub until you switch it off.
- Optional **Google Sheet** sync and an **Excel report**.
 
### What the bot posts (when dry run is off)
 
| Prediction | GitHub label | GitHub issue type |
|---|---|---|
| confident bug | `lazybot:bug` | Bug |
| confident feature request | `lazybot:feature-request` | Feature |
| confident docs | `lazybot:docs` | none |
| confident question | `lazybot:question` | none |
| type below threshold | `lazybot:needs-triage` | none |
 
When there is a team suggestion or a likely duplicate, it also posts one short comment (the numbers here are only an illustration of the format):
 
> **lazybot triage**
>
> - Type: bug (87% confident)
> - Suggested severity: high
> - Suggested team: **ui** (path rule)
> - Possibly related issues: #12 (78%), #5 (71%)
>
> _Automatic suggestions. Maintainers can change labels at any time._
 
Severity is written in that comment only. It is **not** a label and it never decides whether an issue needs review.
 
---
 
##  The big picture
 
```mermaid
flowchart LR
  A[" New issue<br/>on GitHub"] --> B[" Signed webhook"]
  B --> C[" FastAPI backend"]
  C --> D[" Clean text"]
  D --> E[" ML models"]
  E --> F{"Confident<br/>about the type?"}
  F -->|"yes"| G[" Label it<br/>lazybot:bug etc."]
  F -->|"no"| H[" Human review queue<br/>lazybot:needs-triage"]
  E --> I[" Duplicates<br/> Team"]
  I --> J[" One short comment"]
  G --> K[(" Neon Postgres")]
  H --> K
  K --> L[" Dashboard"]
  L -->|"a person corrects it"| M[(" Feedback")]
```
 
---
 
##  The ML, explained
 
This is the core of the project. It is written so you can follow it even if you are new to machine learning.
 
### 1. Two worlds: training (offline) and serving (live)
 
Models are **trained once** on a laptop, in notebooks. They are saved to files in `models/`. The live server only **loads and uses** those files; it never trains.
 
```mermaid
flowchart TD
  subgraph OFFLINE[" OFFLINE: training, run once (ml/ notebooks)"]
    D1["GitHub issues dataset<br/>bug / feature / question / docs"] --> P["01 prepare data<br/>clean, split, check for leaks"]
    D2["Mozilla Bugzilla bugs<br/>severity, duplicates, components"] --> P
    P --> T1["02 train<br/>TYPE and SEVERITY classifiers"]
    P --> T2["03 duplicates<br/>tune the hybrid search"]
    P --> T3["04 teams<br/>tune team routing"]
    T1 --> M[("models/<br/>type_v1, severity_v1<br/>duplicates_v1.json, teams_v1.json")]
    T2 --> M
    T3 --> M
  end
 
  subgraph ONLINE[" ONLINE: the live server (backend/)"]
    M -->|"loaded once at startup"| S["FastAPI<br/>app.state.models"]
    W["New issue webhook"] --> S
    S --> R["Predictions saved to Postgres"]
  end
 
  C["shared/clean_text.py"] -.->|"the same function"| P
  C -.-> S
```
 
> The **same** `clean_text` function is used in training and in production. If the two worlds cleaned text differently, the model would see unfamiliar input in production and get worse. This is called *train/serve skew*, and sharing one function avoids it.
 
### 2. The four models at a glance
 
| Task | The question | Method | Data | Saved as |
|---|---|---|---|---|
| **Type** | Bug, feature, question or docs? | TF-IDF + Logistic Regression | NLBSE'23 GitHub issues | `type_v1.joblib` + `.json` |
| **Severity** | High, medium or low? | TF-IDF + Logistic Regression | Mozilla Bugzilla bugs | `severity_v1.joblib` + `.json` |
| **Duplicates** | Has this been reported before? | MiniLM embeddings + TF-IDF, blended | Mozilla duplicate pairs (for tuning) | `duplicates_v1.json` |
| **Teams** | Who should handle it? | Path rules, then MiniLM vs team descriptions | Mozilla components (for tuning) | `teams_v1.json` |
 
### 3. Step zero: cleaning the text
 
Computers can't read, so text is first cleaned (`shared/clean_text.py`): the title and body are joined, issue-template comments removed, links replaced by the word `url`, memory addresses by `hexaddr`, long numbers by `num`, and the result is cut to 4,000 characters.
 
```text
Input : "App crashes at 0x7ffee1234"  +  "See https://x.com/log <!-- template -->  error 404444"
Output: "App crashes at hexaddr See url error num"
```
 
*Why:* every link and address is unique, so the model can never learn from the raw text. But it *can* learn that "this issue contains a url" is a useful signal.
 
### 4. The datasets
 
Two public datasets are used, one per kind of job:
 
| Dataset | Used for | Why this one |
|---|---|---|
| **NLBSE'23 GitHub issue classification** | **Type** model | Real GitHub issues with human labels: bug, feature, question, documentation |
| **Mozilla "Core" Bugzilla** (fetched with `ml/fetch_bugzilla.py`) | **Severity**, **duplicates** and **teams** | GitHub issues have no reliable severity, but Bugzilla bugs have severity (S1 to S4), known duplicate pairs and a component (a ready-made "team") |
 
**Type data** (`ml/01_prepare_data.ipynb`)
 
| Step | Result |
|---|---|
| Label mapping | `bug` → `bug`, `feature` → `feature_request`, `question` → `question`, `documentation` → `docs` |
| After cleaning and de-duplicating | 147,136 training-pool rows |
| Split (90 / 10, stratified) | **train 132,422 · validation 14,714** |
| Official test set (texts that also appear in train removed) | **test 137,977** |
| Class mix in train | bug 53.2% · feature 36.2% · question 6.1% · docs 4.4% |
| Safety check | `assert not set(test.text) & set(train.text)`, so no test text leaks into training |
 
**Severity data**: **107,249** Mozilla bugs (8,221 flagged duplicates). Bugzilla's severity scale is mapped to three classes (`S1`/`S2` → `high`, `S3` → `medium`, `S4` → `low`). `S1` has only about 46 bugs, too few to learn alone, so it is merged with `S2`.
 
**Why the severity split is by *time*, not random:** the bot predicts the *future* from the *past*, so we train on older bugs and test on newer ones.
 
```mermaid
flowchart LR
  A["TRAIN<br/>38,547 bugs<br/>2023-01 → 2026-03"] --> B["VALIDATION<br/>4,818 bugs<br/>→ 2026-08"] --> C["TEST<br/>4,819 bugs<br/>→ 2026-12"]
```
 
| Split | high | medium | low |
|---|---|---|---|
| Train | 5.5% | 52.1% | 42.4% |
| Validation | 14.8% | 61.1% | 24.1% |
| Test | 6.6% | 67.7% | 25.8% |
 
The mix **drifts over time**. A time-based split exposes that honestly (more on this in the severity section).
 
### 5. How a classifier is trained here (type and severity)
 
```mermaid
flowchart TD
  A["Raw issue text"] --> B["clean_text"]
  B --> C["TF-IDF<br/>words and word-pairs → numbers"]
  C --> D["Logistic Regression<br/>learns a weight per word per class"]
  D --> E["Probabilities<br/>e.g. bug 0.83 · feature 0.10 · question 0.05 · docs 0.02"]
  E --> F["Confidence = the highest probability"]
  F --> G["Pick a threshold on the VALIDATION set<br/>lowest value where the sure predictions<br/>reach the target accuracy"]
  G --> H["Report honest scores on the TEST set"]
  H --> I["Save model.joblib + model.json<br/>classes, threshold, scores, sklearn version"]
```
 
In plain words:
 
- **TF-IDF** turns text into numbers. Words that are rare and informative (like `segfault`) weigh more than common ones (like `the`). It also looks at *pairs* of words (`not working` ≠ `not` + `working`).
- **Logistic Regression** learns, for each class, how much each word votes for it, then converts the votes into probabilities that add up to 1.
- `class_weight="balanced"` makes mistakes on rare classes (docs, question) cost more. Otherwise the model could simply answer "bug" most of the time.
 
```python
make_pipeline(
    TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=200_000, sublinear_tf=True),
    LogisticRegression(max_iter=1000, class_weight="balanced"),
)
```
 
One `Pipeline` object holds both steps, so the server just calls `.predict_proba([text])`.
 
### 6. Model A: Type
 
First, does it beat the dumb baselines? (Macro-F1 gives every class equal weight, so rare classes count.)
 
| Model | Macro-F1 |
|---|---|
| Always answer "bug" | 0.174 |
| Random guess by class share | 0.251 |
| **TF-IDF + Logistic Regression** | **0.700** |
 
Validation report:
 
| Class | Precision | Recall | F1 |
|---|---|---|---|
| bug | 0.908 | 0.846 | 0.876 |
| feature_request | 0.836 | 0.829 | 0.833 |
| docs | 0.520 | 0.663 | 0.583 |
| question | 0.428 | 0.620 | 0.506 |
| **macro average** | 0.673 | 0.740 | **0.700** |
 
**What did it learn?** These are the words each class relies on most, and they make sense, which is the big advantage of a simple model: you can look inside it.
 
| Class | Top words |
|---|---|
| bug | bug, not, reproduce, fix, fails, doesn't, to reproduce, broken, error, expected |
| docs | documentation, docs, document, readme, guide, section, examples, wiki |
| feature_request | feature, add, implement, support, allow, enhancement, improve |
| question | question, how, is there, should we, hello, how to, why |
 
**Choosing the confidence threshold.** This is the key trick:
 
```python
def pick_threshold(conf, correct, target):
    for i in range(30, 100):                 # try 0.30, 0.31, ... 0.99
        t = i / 100
        sure = conf >= t                     # the issues the model is "sure" about
        if sure.any() and correct[sure].mean() >= target:
            return t                         # the LOWEST threshold that reaches the target
    return None
```
 
For every validation issue we know the model's confidence and whether it was right. We look for the **lowest** threshold where the issues the model is sure about are at least **90%** accurate (lowest = automate as much as possible while keeping quality). Result: **0.62**.
 
**Final, honest test result** (data never used to choose anything):
 
> **Type: macro-F1 0.701. The bot labels 72% of issues by itself at 90.0% accuracy. The other 28% go to a person.**
 
### 7. Model B: Severity
 
Same recipe, trained on Mozilla bugs, target accuracy 85%.
 
| Measure | Value |
|---|---|
| Baselines (always "medium" / random) | 0.253 / 0.315 |
| Validation macro-F1 | 0.701 |
| **Test macro-F1** | **0.557** |
| Threshold | 0.74 |
| Test: share auto-labelled | 45% at 80.9% accuracy (target 85% **not reached**) |
 
This is the weakest model, and the project says so openly. The drop from 0.701 to 0.557 shows up *because* the split is by time. Likely reasons (a reading of the notebook output):
 
- The share of `high` bugs moves a lot over time (5.5% → 14.8% → 6.6%).
- It learns from Mozilla/Firefox vocabulary (`crash`, `use after free`, `webrtc`, `mozregression`), which won't transfer perfectly to other projects.
- Severity is a subjective human judgement.
 
**So severity is deliberately limited:** it is a suggestion in the comment, never a label, and never decides review.
 
### 8. The confidence gate
 
```mermaid
flowchart LR
  A["Type probabilities"] --> B{"top probability<br/>≥ 0.62 ?"}
  B -->|"yes"| C["Auto-label<br/>lazybot:bug etc."]
  B -->|"no"| D["needs_review = true<br/>lazybot:needs-triage"]
  D --> E["A person fixes it<br/>dashboard or GitHub label"]
  C --> F["Disagree? change the<br/>lazybot:* label on GitHub"]
  E --> G[("feedback table")]
  F --> G
  G --> H["Dashboard: corrections<br/>and agreement rate"]
  G -.->|"planned, not built yet"| I["Retrain v2"]
```
 
Only the **type** confidence decides whether an issue needs review.
 
### 9. Duplicate detection
 
People describe the same bug in different words, so one method isn't enough:
 
- **TF-IDF** catches shared *exact* terms (error codes, function names).
- **Embeddings** (MiniLM) catch shared *meaning* ("freezes" ≈ "hangs"). An embedding is a list of 384 numbers that captures what a sentence means; similar sentences end up close together.
- **Hybrid** blends both: `score = 0.5 × meaning + 0.5 × keywords`.
 
```mermaid
flowchart LR
  N["New issue"] --> E["MiniLM embedding<br/>384 numbers"]
  E --> Q["pgvector: the 50 nearest OLDER issues<br/>in the same repo (cosine distance)"]
  Q --> D["meaning score"]
  Q --> K["keyword score<br/>TF-IDF fitted on that repo's issues"]
  D --> B["blend 0.5 / 0.5"]
  K --> B
  B --> T{"score ≥ 0.70 ?"}
  T -->|"yes"| R["Show the top 3 as<br/>Possibly related issues"]
  T -->|"no"| X["No suggestion"]
```
 
**How it was evaluated** (`ml/03_duplicates.ipynb`): 107,249 bugs, 5,894 known duplicate pairs. For each duplicate, rank all *older* bugs and check whether the true original appears in the top *k* (Recall@k). The blend weight was tuned on the older half and confirmed on the newer half.
 
| Method (newer half) | Recall@1 | Recall@5 | Recall@10 |
|---|---|---|---|
| TF-IDF only | 0.288 | 0.465 | 0.543 |
| MiniLM only | 0.270 | 0.449 | 0.516 |
| **Hybrid** | **0.312** | **0.522** | **0.597** |
| Production shape (MiniLM top-50, then re-rank) | 0.302 | 0.499 | 0.567 |
 
Blending beat both single methods. The production version is a cheaper two-stage design: the database finds 50 candidates fast, and only those are re-ranked.
 
**Choosing the 0.70 threshold** is a trade-off between helping and spamming:
 
| Threshold | Real duplicates helped | Normal issues that still get a (false) suggestion |
|---|---|---|
| 0.50 | 37% | 61% |
| 0.60 | 26% | 36% |
| **0.70 (chosen)** | **14%** | **20%** |
| 0.80 | 8% | 10% |
 
That is why the comment says "Possibly related issues": it is a hint, and the bot never auto-closes anything.
 
### 10. Team routing
 
```mermaid
flowchart LR
  I["Raw title and body"] --> P{"mentions a file path that<br/>matches a path rule?<br/>last matching rule wins"}
  P -->|"yes"| T1["Team = the rule's owner<br/>score 1.0, reason: path rule"]
  P -->|"no"| Q{"teams configured?"}
  Q -->|"no"| N1["No team"]
  Q -->|"yes"| S["Embedding similarity<br/>issue vs team descriptions"]
  S --> M{"best score ≥ 0.40 ?"}
  M -->|"yes"| T2["Team = best match<br/>reason: description"]
  M -->|"no"| N2["No team"]
```
 
Path rules work like GitHub's CODEOWNERS: if an issue mentions `src/ui/button.tsx` and a rule says `src/ui/* → ui`, the answer is certain. Only when no rule matches does the model compare the issue with each team's short description.
 
Evaluated on the 10 most common Mozilla components acting as "teams" (`ml/04_teams.ipynb`):
 
| Method | Top-1 | Top-3 |
|---|---|---|
| Always the most common team | 0.219 | - |
| **Team descriptions (what v1 ships)** | **0.324** | **0.640** |
| 20 example issues per team | 0.478 | 0.775 |
| All older examples per team | 0.599 | 0.867 |
 
| `min_score` | Issues that get a team | Accuracy of those |
|---|---|---|
| 0.30 | 58% | 0.355 |
| **0.40 (chosen)** | **18%** | **0.520** |
| 0.50 | 3% | 0.705 |
 
Descriptions alone are modest, so a team is suggested only above 0.40. Path rules do the reliable work. Learning from a few examples per team is an easy future upgrade; it is **not built**.
 
### 11. From notebook to live server
 
```mermaid
flowchart TD
  A["Server starts"] --> B["ml.py checks each model file:<br/>scikit-learn version matches?<br/>classes match the json?<br/>threshold between 0 and 1?<br/>embedding size is 384?"]
  B -->|"any check fails"| X["Refuse to start with a clear error"]
  B -->|"all pass"| C["Models kept in memory"]
  C --> D["New issue arrives"]
  D --> E["clean_text"]
  E --> F["embed once with MiniLM"]
  F --> G["route team"]
  E --> H["classify type + severity<br/>probabilities, confidence, confident?"]
  F --> I["find duplicates"]
  G --> J["Triage result"]
  H --> J
  I --> J
```
 
- Models are loaded **once** at startup. Loading MiniLM per request would be far too slow.
- The scikit-learn version is checked **before** a `.joblib` file is opened, because a joblib file is a Python pickle and loading one from a mismatched environment can break or be unsafe.
- An empty text is never "confident".
 
### 12. Learning from people (and what is not built yet)
 
Every correction is saved as a `feedback` row (`source = dashboard` or `label`). The dashboard counts them and shows an **agreement rate** (how often people kept the model's answer). This is a live quality signal.
 
**Retraining on that feedback is not built.** The server loads the v1 files; feedback is stored and counted but does not train a new model. The data collection is in place for it.
 
### 13. Scorecard
 
| Task | Method | Key result | Setting | Verdict |
|---|---|---|---|---|
| **Type** | TF-IDF + LogReg | Test macro-F1 **0.701** (baselines 0.174 / 0.251) | Threshold **0.62**: **72%** auto-labelled at **90.0%** accuracy |  Strong |
| **Severity** | TF-IDF + LogReg | Val 0.701 → **test 0.557** | Threshold **0.74**: 45% auto at 80.9% |  Suggestion only |
| **Duplicates** | MiniLM + TF-IDF | Recall@5 **0.499** (0.522 full hybrid) | Blend 0.5, 50 candidates, threshold **0.70** |  A hint, not a verdict |
| **Teams** | Path rules, then MiniLM | Top-1 **0.324** (baseline 0.219) | Min score **0.40**: 18% coverage at 52% accuracy |  Rules carry the load |
 
<details>
<summary><b> Reproduce or retrain the models</b></summary>
 
The trained `*.joblib` files are **gitignored** (large binaries), but the notebooks that make them are in `ml/`.
 
1. **Get the data**
   - Type data: place the NLBSE'23 issue-classification CSVs in `data/raw/` as `nlbse23-issue-classification-train.csv` and `nlbse23-issue-classification-test.csv`.
   - Bugzilla data: `python ml/fetch_bugzilla.py` (public API, resumable; optional arguments `SINCE` and `MAX_BUGS`). The v1 models used about 107,000 bugs, so use an early start date and a large limit to get something comparable.
2. **Run the notebooks in order** (Jupyter or VS Code, from `ml/`):
 
| Notebook | Does |
|---|---|
| `01_prepare_data.ipynb` | Cleans data, builds the splits, checks for leaks |
| `02_train_models.ipynb` | Trains type and severity, picks thresholds, writes `models/*_v1.joblib` and `*_v1.json` |
| `03_duplicates.ipynb` | Tunes duplicate search, writes `models/duplicates_v1.json` |
| `04_teams.ipynb` | Tunes team routing, writes `models/teams_v1.json` |
 
3. Train and serve with the **same scikit-learn version** (`1.9.1`). It is recorded in each model's json and enforced at startup.
 
</details>
 
---
 
##  Workflow and data flow
 
### A. Getting a repository connected (one time)
 
```mermaid
sequenceDiagram
  autonumber
  actor P as Person
  participant UI as Dashboard (Next.js)
  participant NA as Neon Auth
  participant API as FastAPI
  participant GH as GitHub
 
  P->>UI: Continue with GitHub
  UI->>NA: start GitHub sign-in
  NA->>GH: OAuth
  GH-->>UI: back to /install, signed in
  UI->>API: GET /api/github/repos
  API->>GH: list repos this person admins
  API-->>UI: repos, each with an install link
  P->>UI: pick a repo, Confirm
  UI->>GH: open the GitHub App install page for that repo
  GH-->>UI: redirect to /setup?installation_id=...
  UI->>API: POST /api/installs/claim
  API->>API: tie the installation to the signed-in email
  API->>GH: read up to 30 existing issues
  API->>API: triage them in the background
  UI-->>P: dashboard at /overview
```
 
After this, GitHub also sends `installation` and `installation_repositories` events, which keep the `installs` table up to date (repos added, removed or uninstalled).
 
### B. What happens to every new issue
 
```mermaid
flowchart TD
  gh["GitHub issues webhook"] --> smee["smee.io tunnel (local development)"]
  smee --> hook["POST /webhook"]
  hook --> sig{"HMAC signature valid?"}
  sig -->|"no"| deny["401"]
  sig -->|"yes"| kind{"which event?"}
  kind -->|"installation events"| inst["update the installs table, 200"]
  kind -->|"issues"| known{"repo has a stored installation?"}
  kind -->|"anything else"| ign["ignored"]
  known -->|"no"| unk["401 unknown installation"]
  known -->|"yes"| fast["reply 200 accepted immediately"]
  fast --> bg["background task"]
  bg --> act{"issue action"}
  act -->|"opened, or not saved yet"| tri["triage_issue: ML pipeline"]
  act -->|"closed, reopened, edited, labeled, deleted"| life["apply_lifecycle"]
  tri --> save["save issue, embedding, predictions"]
  save --> dry{"dry_run?"}
  dry -->|"yes"| log["log a dry_run event only"]
  dry -->|"no"| write["add label, set issue type, post comment"]
  write --> ev["log applied or github_error"]
```
 
### C. One issue, step by step
 
```mermaid
sequenceDiagram
  autonumber
  participant GH as GitHub
  participant WH as POST /webhook
  participant BG as Background task
  participant ML as ML (predict.py)
  participant DB as Postgres + pgvector
 
  GH->>WH: "opened" event + signature
  WH->>WH: verify signature, check the installation
  WH-->>GH: 200 accepted (right away)
  WH->>BG: hand over the work
  BG->>DB: load the repo settings (dry_run, teams, thresholds)
  BG->>ML: clean → classify type and severity → embed → route team
  BG->>DB: nearest OLDER issues by cosine distance
  BG->>ML: blend with TF-IDF similarity
  BG->>DB: save issue, embedding, predictions, "triaged" event
  alt dry run (default)
    BG->>DB: log a "dry_run" event
  else dry run is off
    BG->>GH: add label, set issue type, post comment (as the GitHub App)
    BG->>DB: log "applied" or "github_error"
  end
```
 
### D. What lazybot does for each GitHub event
 
| GitHub issue event | What lazybot does |
|---|---|
| `opened` | Full triage (the ML pipeline above) |
| `closed` / `reopened` | Updates the stored issue state |
| `edited` | Updates the stored title (text and embedding are not recomputed) |
| `labeled` | If someone applies a `lazybot:*` label that differs from the prediction, it is saved as **feedback** and the issue leaves the review queue. The bot's own labels are ignored. |
| `deleted` | Removes the issue and its feedback |
| any of these for an unsaved issue | Triages it first, then applies the update |
 
### E. Reliability details
 
- The webhook answers **immediately** and does the slow work in the background, because GitHub expects a quick reply.
- A pool of 64 locks keyed by `(repo, issue number)` stops two deliveries for the same issue from running at once. A unique database rule on `(repo, number)` is the backstop.
- The prediction is **saved before** any GitHub write, so a GitHub outage never loses it. Failures are logged as `github_error` events.
- Triage is **idempotent**: an already saved issue is skipped.
 
---
 
##  Architecture
 
```mermaid
flowchart TD
  subgraph CLIENT["Browser"]
    UI["Next.js dashboard<br/>/ · /overview · /review · /repos · /models · /activity · /install"]
  end
 
  subgraph SERVER["FastAPI backend"]
    WH["/webhook"]
    DASH["/api/* routes"]
    PIPE["triage pipeline<br/>predict.py · duplicates.py · actions.py"]
    MODELS["models in memory<br/>type · severity · duplicates · teams"]
  end
 
  GH["GitHub<br/>App + webhooks + REST API"]
  NA["Neon Auth<br/>GitHub sign-in"]
  DB[("Neon Postgres + pgvector")]
  GS["Google Sheets (optional)"]
 
  GH -->|"signed events"| WH
  WH --> PIPE
  PIPE --> MODELS
  PIPE --> DB
  PIPE -->|"labels, issue type, comments"| GH
  UI -->|"/api/* proxied"| DASH
  UI --> NA
  DASH -->|"checks the session"| NA
  DASH --> DB
  DASH -.-> GS
```
 
### Data model
 
```mermaid
erDiagram
  ISSUE ||--o{ FEEDBACK : corrections
  ISSUE {
    string repo
    int number
    string pred_type
    float type_conf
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
    string sheet_url
  }
  INSTALL {
    int installation_id
    string account_login
    string repo
    string email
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
 
- `issues` has one row per issue (`repo` + `number` is unique). Embeddings are 384-dimensional `vector`s.
- `installs` ties each stored GitHub App installation to the email of the person who claimed it. This is how the dashboard decides which repos you may see.
- `repo_settings` is created the first time a repo is seen, with `dry_run` set to **true**.
- `feedback.source` is `label` (changed on GitHub) or `dashboard` (a review).
- `model_versions` is read by the Models page; nothing writes to it yet (no retraining).
 
### Tech stack
 
| Piece | Technology |
|---|---|
| API | Python 3.12, FastAPI, uvicorn |
| Dashboard | Next.js 16, React 19, Tailwind CSS 4 (Okre design system) |
| Sign-in | Neon Auth with the GitHub provider |
| Database | Neon Postgres, SQLAlchemy, psycopg, pgvector |
| ML | scikit-learn pipelines (joblib), sentence-transformers `all-MiniLM-L6-v2`, CPU PyTorch |
| GitHub | A GitHub App (JWT → installation tokens), signed webhooks |
| Dev tunnel | smee.io |
| Reports | openpyxl (Excel), optional Google Sheet via gspread |
| Tests / CI | pytest (92 tests), local pgvector Postgres, GitHub Actions |
 
---
 
##  Safety and security
 
| Risk | Defence |
|---|---|
| Fake webhook calls | HMAC-SHA256 signature on the raw body, compared in constant time → `401` |
| The bot acting on repos it was never given | The webhook accepts an issue only if its repo has a stored installation |
| Strangers reading the dashboard | A Neon session that has a GitHub account; people only see repos claimed by their own email |
| Breaking a real repo while testing | `dry_run` is **true** by default for every new repo |
| Retries and parallel deliveries | Per-issue locks, a unique `(repo, number)` rule, idempotent triage |
| A GitHub outage | The prediction is saved first; failures are logged as `github_error` |
| An incompatible or corrupted model file | Version, class, threshold and embedding-size checks at startup |
| Malicious text in exports | Excel formula-injection protection |
| A Google Sheet shared too widely | Sync is refused if the sheet is shared by link, domain or group |
| Secrets in Git | `.env`, `.env.local`, private keys (`backend/secrets/`) and model binaries are gitignored |
 
---
 
##  Getting started
 
> **You will need:** Python 3.12, Node.js 20+, Docker (for tests and local Postgres), a free [Neon](https://neon.tech) project, a GitHub account, and the trained model files (see step 4).
 
### 1. Install the backend
 
```bash
git clone https://github.com/lazydevs-in/LazyTriage.git
cd LazyTriage
 
python3.12 -m venv backend/.venv
source backend/.venv/bin/activate            # Windows: backend\.venv\Scripts\activate
pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu    # CPU torch first
pip install -r backend/requirements.txt
```
 
`requirements.txt` pins scikit-learn to **1.9.1**, the version the models were trained with. Don't upgrade it.
 
### 2. Set up Neon (database and sign-in)
 
1. Create a Neon project and copy its **connection string**. It must start with `postgresql+psycopg://` (change the prefix if Neon shows `postgresql://`).
2. Enable **Neon Auth** for the project and turn on the **GitHub** provider.
3. Copy the **Auth base URL** from *Settings → Better Auth → Project Info*. It starts with `https` and already ends in `/auth`.
 
### 3. Create the GitHub App
 
In GitHub: *Settings → Developer settings → GitHub Apps → New GitHub App*. What the code needs:
 
| Setting | Value |
|---|---|
| Webhook | Active. URL = your smee.io channel URL. Secret = a random string you choose (this becomes `GITHUB_WEBHOOK_SECRET`) |
| Setup URL | `http://localhost:3000/setup` |
| Repository permissions | **Issues: Read and write** (labels, issue type, comments, reading issues). Metadata: Read-only |
| Subscribe to events | **Issues** (installation events are sent automatically) |
| After creating | Note the numeric **App ID**, then **generate a private key** (a `.pem` file) |
 
Save the `.pem` as `backend/secrets/github-app.pem` (that folder is gitignored).
 
### 4. Get the model files
 
`/ready` expects these in `models/`: `type_v1.joblib`, `severity_v1.joblib`, `duplicates_v1.json`, `teams_v1.json`. The `.json` files are in the repo; the two `.joblib` files are **gitignored**, so either get them from whoever trained the models or [train them yourself](#13-scorecard) (see *Reproduce or retrain the models*) with the notebooks in `ml/`.
 
### 5. Configure `backend/.env`
 
```bash
cp backend/.env.example backend/.env
```
 
| Name | What to put |
|---|---|
| `DATABASE_URL` | Neon connection string, starting with `postgresql+psycopg://` |
| `NEON_AUTH_BASE_URL` | The Auth base URL from step 2 |
| `GITHUB_WEBHOOK_SECRET` | The webhook secret from step 3 |
| `GITHUB_APP_ID` | The numeric App ID |
| `GITHUB_APP_PRIVATE_KEY` | `secrets/github-app.pem` (a path under `backend/`) or the PEM text itself |
| `HF_HUB_OFFLINE` | `0` on the very first run so MiniLM (~90 MB) can download; `1` afterwards |
| `API_PORT` | Optional, defaults to `8000` |
| `MODELS_DIR` | Optional, defaults to `models/` at the repo root |
| `GOOGLE_SERVICE_ACCOUNT_FILE` | Optional. JSON key for the one service account used by Sheets sync |
 
### 6. Start the API
 
```bash
cd backend
PYTHONPATH=.. python run_dev.py
```
 
`run_dev.py` reads `API_PORT`, picks a host that works (on Windows it falls back from `127.0.0.1` to `localhost` if the port is blocked) and starts uvicorn with reload. The plain alternative:
 
```bash
PYTHONPATH=.. uvicorn app.main:app --reload --env-file .env --host 127.0.0.1 --port 8000
```
 
(`PYTHONPATH=..` lets the backend import the shared `shared/` package. PowerShell: `$env:PYTHONPATH=".."`.)
 
Open **http://127.0.0.1:8000/ready**. You should see `"status": "ok"`. A `503` lists what is missing (database or model files).
 
### 7. Start the dashboard
 
Create `frontend/.env.local`:
 
```env
NEON_AUTH_BASE_URL=<the same Auth base URL>
NEON_AUTH_COOKIE_SECRET=<a long random string, 32+ characters>
# optional: where /api is proxied, default http://127.0.0.1:8000
# API_BASE_URL=http://127.0.0.1:8000
```
 
```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
```
 
### 8. Connect GitHub to your laptop
 
GitHub can't reach `localhost`, so forward the smee channel to the API (keep this running):
 
```bash
npx --yes smee-client --url https://smee.io/YOUR_CHANNEL --target http://127.0.0.1:8000/webhook
```
 
Replace `YOUR_CHANNEL` with your channel path. If you changed `API_PORT`, use that port here.
 
### 9. Install it on a repo and try it
 
1. Open `http://localhost:3000` → **Sign in** → **Continue with GitHub**.
2. On **Connect**, pick a repository you admin → **Confirm** → install the app on GitHub. You land back on the dashboard, and up to 30 existing issues are triaged.
3. Open a new issue in that repo. Look at the **Activity** page: you will see `triaged` and `dry_run` events showing the labels and comment lazybot **would** post. Nothing has touched GitHub yet.
4. When you trust it, open **Repositories** and switch **Dry run** off.
 
**Try it without GitHub:** `backend/scripts/send_event.py` posts one correctly signed fake delivery using the secret in `backend/.env`. Its target repo is the `REPO` constant at the top of the script, so change it to a repo you have installed (the webhook rejects repos with no installation).
 
```bash
cd backend
python scripts/send_event.py 101 --title "App crashes when clicking save"
python scripts/send_event.py 101 --action labeled --label lazybot:docs     # a simulated correction
```
 
### 10. Optional: Google Sheets
 
Put a service-account JSON key path in `GOOGLE_SERVICE_ACCOUNT_FILE`. On **Repositories**, paste each repo's sheet link and share that sheet with the service-account email (shown on the page) as **Editor**. Each newly triaged issue then appends a row, and **Sync to Google Sheet** on the Overview page writes the full report. A sheet problem never undoes labels or comments.
 
### Docker
 
```bash
docker compose up -d db          # pgvector Postgres on port 5434 (used by tests)
docker compose up --build api    # optional API container (reads backend/.env)
```
 
The image uses CPU-only torch and bakes MiniLM in, so it runs offline.
 
---
 
##  API
 
`/webhook` needs only the signature header. `/health` and `/ready` are open. Every `/api/*` route needs a Neon session with a GitHub account.
 
| Method | Path | What it does |
|---|---|---|
| `GET` | `/health` | Process is up |
| `GET` | `/ready` | Database reachable and the four model files exist (503 otherwise) |
| `POST` | `/webhook` | GitHub `ping`, `issues`, `installation` and `installation_repositories` events |
| `GET` | `/api/me` | Signed-in email |
| `GET` | `/api/overview` | Counts, open, needs review, type mix, corrections, errors, installed repos |
| `GET` | `/api/review` | Open issues needing review, least confident first (`limit`, `offset`) |
| `POST` | `/api/issues/{owner}/{name}/{number}/review` | Body `{"type": "<class>"}`; saves feedback and clears review |
| `GET` | `/api/repos` | Settings for repos claimed by the signed-in email |
| `PATCH` | `/api/repos/{owner}/{name}` | Update `enabled`, `dry_run`, `dup_threshold`, `team_min_score`, `teams`, `path_rules`, `sheet_url` |
| `GET` | `/api/github/repos` | Repos you admin on GitHub, each with an install link |
| `POST` | `/api/installs/claim` | Ties an installation to your email, then triages up to 30 existing issues |
| `GET` | `/api/models` | Loaded models, version history, human-vs-bot agreement |
| `GET` | `/api/activity` | Event log, newest first (`limit`, `before_id`, `kind`) |
| `GET` | `/api/report.xlsx` | Excel report of your repos |
| `POST` | `/api/sheet-sync` | Writes each of your repos into its linked sheet |
| `GET` | `/api/sheet-account` | Service-account email to share sheets with |
 
Next.js (not FastAPI) serves `/api/auth/*` for Neon Auth, including sign-out.
 
---
 
##  Project structure
 
```text
LazyTriage/
├── ml/                     training: fetch_bugzilla.py + 4 notebooks (offline)
├── models/                 v1 model metadata and config (+ *.joblib locally, gitignored)
├── shared/                 clean_text + team_match, used by BOTH training and the API
├── backend/
│   ├── app/                  FastAPI application
│   │   ├── main.py             startup (loads models once), /health, /ready
│   │   ├── webhook.py          signature check, event routing, locks, backfill
│   │   ├── pipeline.py         the triage assembly line
│   │   ├── predict.py          runs the ML on one issue
│   │   ├── ml.py               loads models with safety checks
│   │   ├── duplicates.py       pgvector search + TF-IDF blend
│   │   ├── actions.py          plans and writes labels, issue type, comment
│   │   ├── github.py           GitHub App JWT, installation tokens, REST calls
│   │   ├── installs.py         which repo belongs to which installation and email
│   │   ├── lifecycle.py        closed / reopened / edited / labeled / deleted + feedback
│   │   ├── auth.py             Neon session + GitHub account check
│   │   ├── dashboard.py        /api/* routes
│   │   └── report.py, sheet.py Excel report, Google Sheets
│   ├── tests/                pytest
│   ├── scripts/send_event.py a signed local webhook delivery
│   └── run_dev.py            dev launcher (API_PORT, Windows port fallback)
├── frontend/               Next.js: landing, login, overview, review, repos, models, activity, install, setup
├── docker-compose.yml, Dockerfile, .github/workflows/ci.yml
└── data/                  training corpora (gitignored; the API never reads them)
```
 
---
 
##  Testing and CI
 
**92 tests** cover the webhook (signatures, unknown installations, event routing), the install and claim flow, the GitHub App calls, the triage pipeline (redelivery not saved twice, unsure → review), duplicates (older-only, never itself), feedback rules, model loading (a version mismatch refuses **before** unpickling), reports, Sheets and the dashboard.
 
```bash
docker compose up -d db
cd backend && pytest -q
```
 
Tests run against a **real pgvector Postgres** (`TEST_DATABASE_URL` defaults to `postgresql+psycopg://lazytriage:lazytriage@localhost:5434/lazytriage`), not a mock. GitHub Actions runs the same suite on every push to `main` and on pull requests.
