# Argument

Argument is a Python and Flask research workspace that turns a focused question into a publication-ready Markdown report. It combines web search, prompted LLM analysis, fact checking, editing, and optional MySQL persistence in a server-rendered interface with no JavaScript.

## Product tour

The workspace is organized as a five-part research desk:

1. **Question**: enter a research brief and choose `Focused` or `Deep dive`.
2. **Signals**: review the evidence-density and source-quality indicators.
3. **Orchestration**: follow the four agent stages and their completion state.
4. **Evidence**: inspect the source dossier and fact-ledger summary.
5. **Output**: read the final article directly in the page or download it as Markdown.

### Question workspace

The first view keeps the work centered on the research question. The interface provides example prompts, a 500-character brief, depth selection, and one primary action: **Run investigation**.

![Question workspace](screenshots/image.png)

### Agent activity and evidence

Every investigation moves through the Web Researcher, Fact Checker, Draft Writer, and Chief Editor in order. The evidence area summarizes source quality, confidence, confirmed claims, claims needing context, and removed claims.

![Agent activity and source dossier](screenshots/image2.png)

### Publication output

The final Markdown is parsed and rendered directly in the browser. The same generated report can be downloaded through **Download markdown** or **Export report**.

![Publication draft](screenshots/image3.png)

## Workflow

```text
Question
  -> Search
  -> Web Researcher
  -> Fact Checker
  -> Draft Writer
  -> Chief Editor
  -> Markdown parser
  -> Inline report + Markdown download
```

The LangGraph state graph is:

```text
START -> search -> research -> fact_check -> draft -> edit -> END
```

Each stage receives the state produced by the previous stage. The researcher is restricted to retrieved material, the fact checker removes unsupported claims, the writer uses the verified ledger, and the editor improves structure without adding unsupported facts.

## Technology

- **Python 3.10+** and **Flask** for the web application
- **LangGraph** for sequential agent orchestration
- **OpenRouter** through the OpenAI-compatible Python client
- **Tavily** for advanced web search when configured
- **DuckDuckGo** through `ddgs` as the search fallback
- **Markdown** for report-to-HTML rendering
- **SQLAlchemy + PyMySQL** for optional MySQL persistence
- **python-dotenv** for local environment configuration

## Project structure

| Path | Purpose |
| --- | --- |
| `app.py` | Flask routes, page state, fallback report, and Markdown export |
| `llm_pipeline.py` | Search adapters, prompts, LangGraph nodes, and report parsing |
| `db.py` | SQLAlchemy models and MySQL persistence |
| `templates/index.html` | Server-rendered research workspace |
| `styles.css` | Responsive visual design |
| `documenter_config.yaml` | Default model and provider settings |
| `.env` | Local secrets and connection settings; ignored by Git |
| `requirements.txt` | Python package dependencies |
| `PROJECT_DOCUMENTATION.md` | Detailed architecture and operations reference |

## Setup

Create or activate the project environment, then install dependencies:

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Configure `.env` locally:

```dotenv
OPENROUTER_API_KEY=your_private_key
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_MODEL=openai/gpt-4o-mini
TAVILY_API_KEY=your_tavily_key
```

The OpenRouter key is never printed or embedded in code. Restart Flask after changing `.env`.

Start the application:

```powershell
python app.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000).

## Testing

Check whether providers are configured without revealing values:

```powershell
python -c "from dotenv import load_dotenv; import os; load_dotenv(); print('OpenRouter:', bool(os.getenv('OPENROUTER_API_KEY'))); print('Tavily:', bool(os.getenv('TAVILY_API_KEY'))); print('MySQL:', bool(os.getenv('DATABASE_URL') or os.getenv('MYSQL_HOST')))"
```

For a live test, submit a short question such as:

```text
What are the main risks of offshore wind?
```

Expected behavior:

- the page reports `LLM pipeline complete`;
- all four agents show `Complete`;
- the source activity count reflects search results;
- the generated answer is visible under **Publication draft**;
- **Download markdown** exports the same report.

To check syntax:

```powershell
python -m py_compile app.py llm_pipeline.py db.py
```

When no valid OpenRouter key is available, the app uses its local fallback report so the interface can still be tested without API usage.

## Optional MySQL storage

Add the following settings to `.env`:

```dotenv
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=researcher
MYSQL_PASSWORD=your_mysql_password
MYSQL_DATABASE=argument
```

Completed runs are stored in three tables:

- `investigations`: topic, depth, final Markdown, and timestamp
- `agent_outputs`: agent activity associated with each investigation
- `sources`: retrieved source titles, URLs, and content

The tables are created automatically on the first successful save. Database failure does not prevent a report from being displayed.

## Security notes

- `.env` is listed in `.gitignore`.
- Never commit provider keys, MySQL passwords, or generated secret values.
- Set a strong `FLASK_SECRET_KEY` outside local development.
- Review generated reports before publication, especially for high-stakes topics.

## Limitations

- A live request stays open while search and four model calls complete.
- DuckDuckGo availability depends on network and upstream rate limits.
- The current visual source dossier is a presentation summary; live sources are persisted to MySQL but are not yet listed individually in the page.
- The local fallback report is for interface testing and is not current research.

For the complete implementation reference, see [PROJECT_DOCUMENTATION.md](PROJECT_DOCUMENTATION.md).
