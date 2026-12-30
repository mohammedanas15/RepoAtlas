# 🧭 RepoAtlas

**Static Python Codebase Architecture Mapper & Developer Onboarding Guide**

[![Live App](https://img.shields.io/badge/Live_Demo-Streamlit_Community_Cloud-FF4B4B?style=for-the-badge&logo=streamlit)](https://your-app-url.streamlit.app)

> **Live App URL:** `https://your-app-url.streamlit.app` *(replace with your deployed Streamlit Community Cloud link)*
>
> **Demo Screenshot / GIF:**
>
> ![RepoAtlas Demo Placeholder](https://via.placeholder.com/1100x580/0e1117/e6edf3?text=RepoAtlas+Architecture+Graph+%26+Start-Here+Guide+Screenshot)

---

## The Problem

When joining a new Python project or auditing an unfamiliar open-source repository, developers lose hours clicking through folders trying to answer four basic questions:

1. **Where does execution actually begin?**
2. **Which files are the core architectural hubs vs. peripheral helpers?**
3. **How do modules depend on one another—and are there hidden circular imports?**
4. **Which 5 files should I read first?**

## How RepoAtlas Works (Zero AI Guesswork)

RepoAtlas relies 100% on deterministic static analysis rather than LLM hallucinations:

1. **GitHub REST API Fetcher (`src/github_fetcher.py`)**: Reads repository metadata and the recursive Git tree, filters out tests/docs/vendor noise, prioritizes shallow package roots, and downloads Python files concurrently.
2. **Python AST Import Parser (`src/parser.py`)**: Parses every file with Python's built-in `ast` module, resolves both absolute and relative imports (including `__init__.py` and `src/` layouts) against actual repo file paths, and constructs a directed `networkx.DiGraph`.
3. **Graph Metrics & Onboarding Ranker (`src/parser.py`)**: Computes PageRank centrality, afferent/efferent coupling (`in_degree`, `out_degree`), detects circular imports via `nx.simple_cycles`, and deterministically ranks the top 5 **"Start Here"** files.
4. **Interactive Visual Map (`src/graph_viz.py`)**: Renders a dark-themed PyVis network color-coded by top-level folder, sized by importance, with gold borders on **Start Here** files and coral-red highlights on circular import edges.

---

## Project Structure

```text
RepoAtlas/
├── app.py                     # Streamlit dashboard UI
├── requirements.txt           # Minimal dependencies for Streamlit Community Cloud
├── README.md                  # Documentation & deployment guide
├── .gitignore                 # Ignore venv, __pycache__, .env, .streamlit/secrets.toml
├── samples/                   # 3 pre-cached JSON demos for instant 1-click exploration
│   ├── sample_fastapi_app.json
│   ├── sample_cli_tool.json
│   └── sample_ai_pipeline.json
├── scripts/
│   └── cache_repo.py          # CLI helper to analyze & cache any GitHub repo to samples/
└── src/
    ├── __init__.py
    ├── github_fetcher.py      # GitHub REST API tree & concurrent raw file fetcher
    ├── parser.py              # AST static import parser + NetworkX metrics & ranking
    └── graph_viz.py           # Interactive PyVis HTML graph generator
```

---

## Local Setup

```bash
git clone https://github.com/<your-username>/RepoAtlas.git
cd RepoAtlas

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

### Optional: Higher GitHub Rate Limits

Unauthenticated GitHub REST requests are capped at 60 requests/hour. Set `GITHUB_TOKEN` in your environment (or `.streamlit/secrets.toml`) to raise the limit to **5,000 requests/hour**:

```bash
export GITHUB_TOKEN="ghp_your_token_here"
```

### Caching Your Own Demo Samples

```bash
python scripts/cache_repo.py https://github.com/pallets/flask -o samples/sample_flask.json
```
