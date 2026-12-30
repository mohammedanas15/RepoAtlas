# 🧭 RepoAtlas

**Static Python Codebase Architecture Mapper & Developer Onboarding Guide**

[![Live App](https://img.shields.io/badge/Live%20Demo-Streamlit%20Community%20Cloud-FF4B4B?style=for-the-badge&logo=streamlit)](https://repoatlas.streamlit.app)

> **Live App URL:** [https://repoatlas.streamlit.app](https://repoatlas.streamlit.app)
>
> **Dashboard Preview:**
>
> ![RepoAtlas Dashboard](Screenshot%20%2818%29.png)

---

## The Problem

When joining a new Python project or auditing an unfamiliar open-source repository, developers lose hours clicking through folders trying to answer four basic questions:

1. **Where does execution actually begin?**
2. **Which files are the core architectural hubs vs. peripheral helpers?**
3. **How do modules depend on one another—and are there hidden circular imports?**
4. **Which 5 files should I read first?**

## How RepoAtlas Works (Zero AI Guesswork)

RepoAtlas relies 100% on deterministic static analysis rather than LLM hallucinations:

1. **GitHub REST API Fetcher (`src/github_fetcher.py`)**: Reads repository metadata and the recursive Git tree, filters out tests/docs/vendor noise, prioritizes shallow package roots, and downloads `.py` files concurrently without cloning to disk.
2. **Python AST Import Parser (`src/parser.py`)**: Parses every file with Python's built-in `ast` module without executing untrusted code, resolves both absolute and relative imports (including `__init__.py` and `src/` layouts), and constructs a directed dependency graph (`networkx.DiGraph`).
3. **Graph Metrics & Onboarding Ranker (`src/parser.py`)**: Computes PageRank centrality, afferent/efferent coupling (`in_degree`, `out_degree`), detects circular imports via `nx.simple_cycles()`, and generates a deterministic top-5 **Start Here** reading order.
4. **Interactive Visual Map (`src/graph_viz.py`)**: Renders a dark-themed PyVis network color-coded by top-level folder, sized by importance, with gold borders on **Start Here** files and coral-red highlights on circular edges.

---

## Key Features

* **Live GitHub Repository Analysis**: Paste any public Python GitHub URL (e.g., `https://github.com/pallets/click`) to map its internal import graph in seconds.
* **Instant Offline Demo Snapshots**: One-click pre-analyzed architectures (*FastAPI Backend*, *Python CLI Tool*, and *AI / Data Pipeline*) load immediately with zero API calls.
* **Interactive Dependency Graph**: Filter by folder, highlight specific modules, hide isolated files, and toggle force-directed graph physics from the sidebar.
* **Circular Dependency Detection**: Automatically flags circular import loops in both the visual graph and the **Cycles & Warnings** tab.
* **Exportable Onboarding Guide**: Download the ranked **Start Here** reading plan, coupling stats, and cycle warnings as a clean `.md` file.

---

## Tech Stack

* **Language:** Python
* **Static Analysis:** Python `ast` module (standard library)
* **Graph Engine:** NetworkX (`DiGraph`, PageRank, `simple_cycles`)
* **Visualization:** PyVis / Vis.js
* **Frontend & Hosting:** Streamlit + Streamlit Community Cloud
* **API Client:** `requests` + `concurrent.futures.ThreadPoolExecutor`

---

## Project Structure

```text
RepoAtlas/
├── .streamlit/
│   └── config.toml                # Custom dark theme configuration
├── samples/
│   ├── sample_ai_pipeline.json    # Offline demo: AI / Data Pipeline
│   ├── sample_cli_tool.json       # Offline demo: Python CLI Tool
│   └── sample_fastapi_app.json    # Offline demo: FastAPI Backend
├── scripts/
│   └── cache_repo.py              # Utility to snapshot repositories to JSON
├── src/
│   ├── github_fetcher.py          # GitHub Trees API & parallel .py downloader
│   ├── parser.py                  # AST parsing, import resolution & NetworkX ranking
│   └── graph_viz.py               # Interactive PyVis HTML graph generator
├── app.py                         # Main Streamlit dashboard & Markdown exporter
└── requirements.txt               # Core dependencies
```

---

## Run Locally

```bash
git clone https://github.com/mohammedanas15/RepoAtlas.git
cd RepoAtlas
python -m venv .venv
```

Activate the virtual environment:

* **Windows:** `.\.venv\Scripts\activate`
* **macOS / Linux:** `source .venv/bin/activate`

Install dependencies and launch:

```bash
pip install -r requirements.txt
streamlit run app.py
```

### Avoiding GitHub API Rate Limits (Optional)

Unauthenticated GitHub API requests are capped at **60 requests/hour**. To raise the limit to **5,000 requests/hour**, paste a Personal Access Token into the **Custom GitHub Token** field in the app sidebar, or set `GITHUB_TOKEN` in your Streamlit Cloud **Secrets**.
