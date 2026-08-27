# Argument Research Workspace

## 1. Overview

Argument is a Python and Flask research workspace that turns a question into a cited Markdown report through four sequential roles:

1. **Web Researcher** collects search-backed notes and counter-evidence.
2. **Fact Checker** audits claims against the collected material and assigns confidence.
3. **Draft Writer** turns the verified ledger into a 1,000+ word article.
4. **Chief Editor** removes repetition, preserves caveats, and returns the final Markdown.

The browser interface is server-rendered and contains no JavaScript. A submitted form performs the workflow on the server and returns the completed report in the page.

## 2. Architecture

```text
Browser
  |
  | GET /
  v
Flask application (app.py)
  |
  | POST /investigate
  v
LangGraph state graph (llm_pipeline.py)
  |
  +--> Tavily search, when TAVILY_API_KEY is set
  |    DuckDuckGo search otherwise
  |
  +--> OpenRouter via OpenAI Python client
  |      search-backed research prompt
  |      fact-check prompt
  |      draft prompt
  |      editor prompt
  |
  +--> Markdown parser -> HTML shown in the report page
  |
  +--> Optional SQLAlchemy/MySQL persistence (db.py)
```

### Source files

| File | Responsibility |
| --- | --- |
| `app.py` | Flask routes, request handling, fallback report, session-backed export |
| `llm_pipeline.py` | LangGraph state, search adapters, four prompts, Markdown conversion |
| `db.py` | SQLAlchemy models, MySQL URL construction, persistence |
| `templates/index.html` | Server-rendered workspace and report view |
| `styles.css` | Responsive visual design |
| `documenter_config.yaml` | Default model and provider configuration |
| `.env` | Local secrets and environment configuration; never commit |
| `requirements.txt` | Python dependencies |

## 3. Request flow

### Initial page

`GET /` renders the default question and a local fallback report. The page shows whether the environment is ready for the LLM pipeline or will use the local fallback.

### Investigation

`POST /investigate` accepts:

- `topic`: research question, truncated to 500 characters
- `depth`: `Focused` or `Deep dive`

When a valid `OPENROUTER_API_KEY` is available, `LLMResearchPipeline.run()` compiles and invokes this graph:

```text
START -> search -> research -> fact_check -> draft -> edit -> END
```

Each node receives the state produced by the previous node. The final Markdown is parsed to HTML for inline display and saved in the Flask session for export.

If the provider or search request fails, the route keeps the app usable by returning the local fallback report and activity log. The exception type is recorded in server state, not the secret or provider response.

### Export

`GET /export?topic=...` returns a Markdown attachment named `research-report.md`. If the topic matches the latest completed run in the Flask session, the exported content is the generated report. Otherwise, the endpoint returns the deterministic fallback report for that topic.

## 4. Provider configuration

Load variables through `python-dotenv`. Values belong in `.env`, which is ignored by Git.

```dotenv
OPENROUTER_API_KEY=your_private_key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openai/gpt-4o-mini
TAVILY_API_KEY=
```

The OpenAI-compatible client sends requests to OpenRouter using `OPENROUTER_BASE_URL`. `OPENROUTER_MODEL` overrides the model in `documenter_config.yaml`; the YAML value is the fallback.

Search selection:

- `TAVILY_API_KEY` present: use Tavily advanced search, up to 10 results.
- `TAVILY_API_KEY` absent: use DuckDuckGo through `ddgs`.

Never print, commit, or include API keys in source code, logs, screenshots, or documentation.

## 5. MySQL persistence

MySQL is optional. The app only attempts a database connection when either `DATABASE_URL` or the required `MYSQL_*` values are present.

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=researcher
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=argument
```

The application creates tables automatically with SQLAlchemy:

### `investigations`

Stores the question, selected depth, final Markdown, and creation timestamp.

### `agent_outputs`

Stores one activity record for each named agent and links it to an investigation.

### `sources`

Stores source title, URL, retrieved content, and its investigation foreign key.

A database failure does not discard a successful LLM report. The page still renders the report, while the database save is skipped.

## 6. Installation and startup

Use the project virtual environment when available:

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:8000`.

For a production deployment, run Flask behind a production WSGI server and set a strong `FLASK_SECRET_KEY`:

```dotenv
FLASK_SECRET_KEY=replace_with_a_random_secret
```

The current `app.py` debug server is intended for local development.

## 7. Testing checklist

### Configuration check

This checks only whether values exist; it never prints their contents:

```powershell
python -c "from dotenv import load_dotenv; import os; load_dotenv(); print('OpenRouter:', bool(os.getenv('OPENROUTER_API_KEY'))); print('Tavily:', bool(os.getenv('TAVILY_API_KEY'))); print('MySQL:', bool(os.getenv('DATABASE_URL') or os.getenv('MYSQL_HOST')))"
```

### Local fallback test

1. Leave `OPENROUTER_API_KEY` empty or use the placeholder value.
2. Start `python app.py`.
3. Open the workspace and submit a question.
4. Confirm the page shows `Local fallback`, no JavaScript is loaded, and the report appears inline.

### Live provider test

1. Set valid OpenRouter and Tavily keys in `.env`.
2. Restart Flask so dotenv values are loaded.
3. Submit a short question such as `What are the main risks of offshore wind?`.
4. Confirm `LLM pipeline complete`, four completed agents, source activity, and an inline generated report.

A live run makes one search request and four model calls, so it may consume provider quota.

### MySQL test

After a successful live run, verify rows:

```sql
SELECT COUNT(*) FROM investigations;
SELECT COUNT(*) FROM agent_outputs;
SELECT COUNT(*) FROM sources;
```

### Static checks

```powershell
python -m py_compile app.py llm_pipeline.py db.py
```

## 8. Prompting rules

The prompts intentionally impose evidence boundaries:

- The researcher may use only supplied search results.
- The researcher must not invent sources, URLs, quotations, statistics, or dates.
- The fact checker removes unsupported claims instead of repairing them by guesswork.
- The writer must use the verified ledger and preserve caveats.
- The editor may improve structure and prose but may not add facts absent from the ledger.

These rules reduce unsupported claims, but they do not replace human review. A publication-ready report should still be checked by a subject-matter reviewer, especially for high-stakes topics.

## 9. Operational limitations

- The current session stores only the latest generated report for export.
- The source dossier in the visual workspace is currently a static presentation block; live search sources are persisted when MySQL is enabled but are not yet rendered individually in the page.
- There is no background job queue, so a live request remains open while search and four model calls complete.
- DuckDuckGo availability can vary by network and upstream rate limits.
- The local fallback is a demo report, not a substitute for current research.
