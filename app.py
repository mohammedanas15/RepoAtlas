"""RepoAtlas — Interactive Python Codebase Architecture & Onboarding Mapper."""

from __future__ import annotations

import html
import json
import os
from pathlib import Path

import streamlit as st

from src.github_fetcher import GitHubFetcherError, fetch_repo_python_files
from src.graph_viz import (
    CYCLE_EDGE_COLOR,
    START_HERE_BORDER,
    build_interactive_graph_html,
    get_folder_color_map,
)
from src.parser import analyze_codebase

SAMPLES_DIR = Path(__file__).resolve().parent / "samples"

DEMO_CATALOG = [
    ("FastAPI Backend", "sample_fastapi_app.json", "20 files"),
    ("Python CLI Tool", "sample_cli_tool.json", "16 files"),
    ("AI / Data Pipeline", "sample_ai_pipeline.json", "17 files"),
]

ROLE_STYLE = {
    "Entry Point": ("rgba(250, 204, 21, 0.14)", "#fde047", "#facc15"),
    "Core Hub": ("rgba(56, 189, 248, 0.14)", "#7dd3fc", "#38bdf8"),
    "Orchestrator": ("rgba(167, 139, 250, 0.14)", "#c4b5fd", "#a78bfa"),
    "Key Module": ("rgba(52, 211, 153, 0.14)", "#6ee7b7", "#34d399"),
}

st.set_page_config(
    page_title="RepoAtlas",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="collapsed",
)

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
}

code, pre, .mono {
    font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace !important;
}

/* Hide default Streamlit clutter while preserving sidebar expand button */
#MainMenu { visibility: hidden; }
footer { visibility: hidden; }
[data-testid="stToolbar"] { visibility: hidden; }
[data-testid="stHeader"] {
    background: transparent !important;
    height: 2.1rem;
}

.block-container {
    max-width: 1460px;
    padding-top: 0.6rem;
    padding-bottom: 1.5rem;
    padding-left: 1.8rem;
    padding-right: 1.8rem;
}

/* Compact Hero Header with gradient accent line */
.atlas-hero {
    position: relative;
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 0.85rem;
    background: #11161f;
    border: 1px solid #263042;
    border-radius: 12px;
    padding: 0.8rem 1.25rem;
    margin-bottom: 0.75rem;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.28);
}
.atlas-hero::before {
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 2px;
    background: linear-gradient(90deg, #38bdf8 0%, #818cf8 50%, #34d399 100%);
}
.atlas-brand {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    flex-wrap: wrap;
}
.atlas-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    padding: 0.26rem 0.68rem;
    border-radius: 8px;
    background: linear-gradient(135deg, rgba(56, 189, 248, 0.16), rgba(129, 140, 248, 0.16));
    border: 1px solid rgba(56, 189, 248, 0.38);
    color: #f8fafc;
    font-size: 0.98rem;
    font-weight: 700;
    letter-spacing: -0.02em;
}
.atlas-tagline {
    font-size: 0.85rem;
    color: #94a3b8;
}
.atlas-status-pill {
    display: inline-flex;
    align-items: center;
    gap: 0.48rem;
    padding: 0.32rem 0.78rem;
    border-radius: 999px;
    background: #0b0f17;
    border: 1px solid #263042;
    font-size: 0.78rem;
    color: #cbd5e1;
}
.status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #34d399;
    box-shadow: 0 0 8px rgba(52, 211, 153, 0.75);
}

/* Command bar inputs & pill demo buttons */
[data-testid="stTextInput"] input {
    background-color: #11161f !important;
    border: 1px solid #263042 !important;
    border-radius: 10px !important;
    color: #f1f5f9 !important;
    font-size: 0.88rem !important;
    padding: 0.5rem 0.85rem !important;
}
[data-testid="stTextInput"] input:focus {
    border-color: #38bdf8 !important;
    box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.35) !important;
}
div.stButton > button {
    border-radius: 999px !important;
    font-weight: 500 !important;
    font-size: 0.8rem !important;
    padding: 0.36rem 0.85rem !important;
    border: 1px solid #263042 !important;
    background-color: #11161f !important;
    color: #cbd5e1 !important;
    transition: all 0.16s ease !important;
}
div.stButton > button:hover {
    border-color: #38bdf8 !important;
    color: #ffffff !important;
    background-color: #172030 !important;
}
div.stButton > button[kind="primary"] {
    border-radius: 10px !important;
    padding: 0.48rem 1rem !important;
    background: linear-gradient(135deg, #0284c7, #2563eb) !important;
    border: 1px solid rgba(56, 189, 248, 0.5) !important;
    color: #ffffff !important;
    font-size: 0.86rem !important;
    font-weight: 600 !important;
}
div.stButton > button[kind="primary"]:hover {
    background: linear-gradient(135deg, #0ea5e9, #3b82f6) !important;
    box-shadow: 0 6px 18px rgba(14, 165, 233, 0.28) !important;
}
div.stDownloadButton > button {
    border-radius: 9px !important;
    border: 1px solid #263042 !important;
    background-color: #11161f !important;
    color: #e2e8f0 !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
}
div.stDownloadButton > button:hover {
    border-color: #38bdf8 !important;
    color: #ffffff !important;
}

/* 4 Styled KPI Metric Cards */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0.7rem;
    margin: 0.55rem 0 0.9rem 0;
}
@media (max-width: 900px) {
    .kpi-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}
.kpi-card {
    background: #11161f;
    border: 1px solid #263042;
    border-radius: 12px;
    padding: 0.78rem 0.95rem;
    transition: border-color 0.16s ease, background-color 0.16s ease;
}
.kpi-card:hover {
    border-color: #38bdf8;
    background: #141b26;
}
.kpi-label {
    font-size: 0.71rem;
    text-transform: uppercase;
    letter-spacing: 0.07em;
    color: #8b9bb4;
    font-weight: 600;
}
.kpi-value {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 1.48rem;
    font-weight: 600;
    color: #f8fafc;
    margin-top: 0.25rem;
    line-height: 1.2;
}
.kpi-value-hub {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.95rem;
    font-weight: 600;
    color: #38bdf8;
    margin-top: 0.44rem;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.kpi-sub {
    font-size: 0.73rem;
    color: #64748b;
    margin-top: 0.2rem;
}

/* Legend Pills */
.legend-bar {
    display: flex;
    flex-wrap: wrap;
    gap: 0.38rem;
    margin: 0.25rem 0 0.55rem 0;
}
.legend-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.36rem;
    padding: 0.2rem 0.58rem;
    border-radius: 999px;
    background: #11161f;
    border: 1px solid #263042;
    font-size: 0.74rem;
    color: #cbd5e1;
}
.legend-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
}

/* Tabs polish */
[data-baseweb="tab-list"] {
    gap: 0.3rem;
    background: #11161f;
    padding: 0.28rem;
    border-radius: 10px;
    border: 1px solid #263042;
}
button[data-baseweb="tab"] {
    border-radius: 8px !important;
    padding: 0.4rem 0.8rem !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    color: #94a3b8 !important;
}
button[data-baseweb="tab"][aria-selected="true"] {
    background: #1e293b !important;
    color: #f8fafc !important;
}
[data-baseweb="tab-highlight"] {
    display: none !important;
}

/* Start Here Cards */
.start-card {
    background: #11161f;
    border: 1px solid #263042;
    border-left: 3px solid #facc15;
    border-radius: 10px;
    padding: 0.76rem 0.9rem;
    margin-bottom: 0.55rem;
    transition: border-color 0.15s ease;
}
.start-card:hover {
    border-color: #3b4b66;
}
.start-card-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.45rem;
    flex-wrap: wrap;
}
.rank-num {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 21px;
    height: 21px;
    border-radius: 6px;
    background: rgba(250, 204, 21, 0.15);
    color: #fde047;
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.75rem;
    font-weight: 700;
    margin-right: 0.42rem;
}
.file-path-title {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.83rem;
    font-weight: 600;
    color: #f1f5f9;
}
.role-badge {
    display: inline-block;
    padding: 0.14rem 0.5rem;
    border-radius: 999px;
    font-size: 0.71rem;
    font-weight: 600;
}
.start-reason {
    margin-top: 0.38rem;
    color: #cbd5e1;
    font-size: 0.82rem;
    line-height: 1.42;
}
.meta-pills {
    display: flex;
    flex-wrap: wrap;
    gap: 0.32rem;
    margin-top: 0.45rem;
}
.meta-pill {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.7rem;
    padding: 0.12rem 0.46rem;
    border-radius: 6px;
    background: #0b0f17;
    border: 1px solid #263042;
    color: #94a3b8;
}
.sym-chip {
    display: inline-block;
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.71rem;
    padding: 0.13rem 0.44rem;
    border-radius: 6px;
    background: rgba(56, 189, 248, 0.08);
    border: 1px solid rgba(56, 189, 248, 0.22);
    color: #bae6fd;
    margin: 0.16rem 0.26rem 0 0;
}
.cycle-pill {
    background: rgba(248, 81, 73, 0.08);
    border: 1px solid rgba(248, 81, 73, 0.32);
    border-radius: 10px;
    padding: 0.68rem 0.88rem;
    margin-bottom: 0.55rem;
    color: #fecaca;
    font-size: 0.82rem;
}
.cycle-chain {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 0.78rem;
    color: #fda4af;
    margin-top: 0.28rem;
    word-break: break-word;
}
.inspector-stat-row {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0.5rem;
    margin: 0.45rem 0 0.75rem 0;
}
.inspector-stat {
    background: #11161f;
    border: 1px solid #263042;
    border-radius: 9px;
    padding: 0.52rem 0.68rem;
    text-align: center;
}
.inspector-stat-val {
    font-family: 'JetBrains Mono', ui-monospace, monospace;
    font-size: 1.12rem;
    font-weight: 600;
    color: #f8fafc;
}
.inspector-stat-lbl {
    font-size: 0.68rem;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #8b9bb4;
}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _get_secret_token() -> str | None:
    env_token = (os.getenv("GITHUB_TOKEN") or "").strip()
    if env_token:
        return env_token
    try:
        secret_token = str(st.secrets.get("GITHUB_TOKEN", "")).strip()
        return secret_token or None
    except Exception:
        return None


@st.cache_data(show_spinner=False)
def load_sample_analysis(filename: str) -> dict:
    path = SAMPLES_DIR / filename
    return json.loads(path.read_text(encoding="utf-8"))


@st.cache_data(ttl=600, show_spinner=False)
def analyze_live_repo(repo_url: str, token: str | None, max_files: int) -> dict:
    repo_data = fetch_repo_python_files(repo_url=repo_url, token=token, max_files=max_files)
    return analyze_codebase(repo_data)


def _build_onboarding_markdown(analysis: dict) -> str:
    stats = analysis.get("stats", {})
    lines = [
        f"# {analysis.get('repo_name', 'Repository')} — Developer Onboarding Guide",
        "",
        f"> Generated statically by **RepoAtlas** (branch `{analysis.get('default_branch', 'main')}`)",
        "",
        "## Snapshot",
        "",
        f"- **Python Files Analyzed:** {stats.get('analyzed_files', 0)} / {stats.get('total_py_files', 0)}",
        f"- **Internal Dependencies:** {stats.get('internal_dependencies', 0)}",
        f"- **Core Hub File:** `{stats.get('core_hub') or 'N/A'}`",
        f"- **Circular Imports Detected:** {stats.get('circular_imports_count', 0)}",
        "",
        "## Start Here: Read These Files First",
        "",
    ]

    start_here = analysis.get("start_here", [])
    if not start_here:
        lines.append("_No Python files ranked._")
    else:
        for item in start_here:
            symbols = ", ".join(item.get("functions_classes", [])[:6]) or "Module-level logic"
            lines.extend(
                [
                    f"### {item['rank']}. `{item['id']}` ({item.get('role', 'Module')})",
                    f"- **Why read first:** {item['reason']}",
                    f"- **Metrics:** {item['loc']} LOC | Imported by {item['in_degree']} | Imports {item['out_degree']}",
                    f"- **Key symbols:** `{symbols}`",
                    "",
                ]
            )

    lines.extend(["## Circular Dependency Warnings", ""])
    cycles = analysis.get("cycles", [])
    if not cycles:
        lines.append("- Zero circular imports detected across analyzed internal modules.")
    else:
        for idx, cycle in enumerate(cycles, start=1):
            chain = " -> ".join(cycle + [cycle[0]])
            lines.append(f"- **Cycle #{idx} ({len(cycle)} files):** `{chain}`")

    warnings = stats.get("warnings", [])
    if warnings:
        lines.extend(["", "## Parser & Fetch Warnings", ""])
        for warn in warnings:
            lines.append(f"- {warn}")

    lines.append("")
    return "\n".join(lines)


def _render_hero_header(analysis: dict, active_source: str) -> None:
    repo_name = html.escape(analysis.get("repo_name", "unknown/repo"))
    branch = html.escape(analysis.get("default_branch", "main"))
    source_label = html.escape(active_source)
    st.markdown(
        f"""
        <div class="atlas-hero">
            <div class="atlas-brand">
                <span class="atlas-badge">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
                        <circle cx="12" cy="12" r="10"></circle>
                        <polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" fill="rgba(56,189,248,0.28)"></polygon>
                    </svg>
                    RepoAtlas
                </span>
                <span class="atlas-tagline">Static Python AST Dependency Mapper &amp; Onboarding Guide</span>
            </div>
            <div class="atlas-status-pill">
                <span class="status-dot"></span>
                <span><code style="color:#7dd3fc;">{repo_name}</code> &bull; {branch} &bull; {source_label}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_kpi_strip(stats: dict) -> None:
    py_count = int(stats.get("analyzed_files", 0))
    total_py = int(stats.get("total_py_files", py_count))
    deps_count = int(stats.get("internal_dependencies", 0))
    core_hub = stats.get("core_hub") or "N/A"
    cycles_count = int(stats.get("circular_imports_count", 0))

    cycle_color = "#f87171" if cycles_count > 0 else "#34d399"
    cycle_sub = "Circular cycle(s) flagged" if cycles_count > 0 else "Clean DAG (0 cycles)"
    py_sub = f"of {total_py} eligible files" if total_py > py_count else "AST parsed successfully"

    st.markdown(
        f"""
        <div class="kpi-grid">
            <div class="kpi-card">
                <div class="kpi-label">Python Files</div>
                <div class="kpi-value">{py_count}</div>
                <div class="kpi-sub">{py_sub}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Internal Dependencies</div>
                <div class="kpi-value">{deps_count}</div>
                <div class="kpi-sub">Resolved AST import edges</div>
            </div>
            <div class="kpi-card" title="{html.escape(core_hub)}">
                <div class="kpi-label">Core Hub File</div>
                <div class="kpi-value-hub">{html.escape(core_hub)}</div>
                <div class="kpi-sub">Highest afferent coupling</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Circular Imports</div>
                <div class="kpi-value" style="color:{cycle_color};">{cycles_count}</div>
                <div class="kpi-sub">{cycle_sub}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_folder_legend(analysis: dict, visible_folders: list[str] | None = None) -> None:
    folder_colors = get_folder_color_map(analysis)
    allowed = set(visible_folders) if visible_folders is not None else set(folder_colors.keys())
    chips = [
        f"<span class='legend-chip'><span class='legend-dot' style='background:{color};'></span>{html.escape(folder)}</span>"
        for folder, color in folder_colors.items()
        if folder in allowed
    ]
    chips.append(
        f"<span class='legend-chip'><span class='legend-dot' style='background:{START_HERE_BORDER};'></span>Start Here</span>"
    )
    chips.append(
        f"<span class='legend-chip'><span class='legend-dot' style='background:{CYCLE_EDGE_COLOR};'></span>Circular Edge</span>"
    )
    st.markdown(f"<div class='legend-bar'>{''.join(chips)}</div>", unsafe_allow_html=True)


def _render_start_here_tab(analysis: dict) -> None:
    start_here = analysis.get("start_here", [])
    if not start_here:
        st.info("No Python files found to rank.")
        return

    st.caption("Deterministic reading order from entry points, PageRank, and afferent coupling.")
    for item in start_here:
        role = item.get("role", "Key Module")
        badge_bg, badge_fg, border_accent = ROLE_STYLE.get(
            role, ("rgba(56, 189, 248, 0.14)", "#7dd3fc", "#38bdf8")
        )
        symbols = item.get("functions_classes", [])[:4]
        sym_html = "".join(
            f"<span class='sym-chip'>{html.escape(sym)}</span>" for sym in symbols
        ) or "<span class='meta-pill'>Module-level script</span>"

        st.markdown(
            f"""
            <div class="start-card" style="border-left-color:{border_accent};">
                <div class="start-card-head">
                    <div>
                        <span class="rank-num">{item['rank']}</span>
                        <span class="file-path-title">{html.escape(item['id'])}</span>
                    </div>
                    <span class="role-badge" style="background:{badge_bg};color:{badge_fg};">{html.escape(role)}</span>
                </div>
                <div class="start-reason">{html.escape(item['reason'])}</div>
                <div class="meta-pills">
                    <span class="meta-pill">{item['loc']} LOC</span>
                    <span class="meta-pill">Imported by {item['in_degree']}</span>
                    <span class="meta-pill">Imports {item['out_degree']}</span>
                </div>
                <div style="margin-top:0.4rem;">{sym_html}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def _render_inspector_tab(analysis: dict) -> None:
    nodes = analysis.get("nodes", [])
    if not nodes:
        st.info("No analyzed files available.")
        return

    node_map = {n["id"]: n for n in nodes}
    sorted_ids = sorted(node_map.keys())
    selected_id = st.selectbox("Inspect module", options=sorted_ids, label_visibility="collapsed")
    node = node_map[selected_id]

    st.markdown(
        f"""
        <div class="inspector-stat-row">
            <div class="inspector-stat">
                <div class="inspector-stat-val">{node['loc']}</div>
                <div class="inspector-stat-lbl">LOC</div>
            </div>
            <div class="inspector-stat">
                <div class="inspector-stat-val">{node['out_degree']}</div>
                <div class="inspector-stat-lbl">Imports</div>
            </div>
            <div class="inspector-stat">
                <div class="inspector-stat-val">{node['in_degree']}</div>
                <div class="inspector-stat-lbl">Imported By</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        f"<div style='margin-bottom:0.65rem;'>"
        f"<span class='meta-pill'>Folder: <code style='color:#7dd3fc;'>{html.escape(node['folder'])}</code></span> "
        f"<span class='meta-pill'>PageRank: <code style='color:#e2e8f0;'>{node['pagerank']:.5f}</code></span>"
        f"</div>",
        unsafe_allow_html=True,
    )

    st.markdown("**Internal Imports**")
    if node["imports"]:
        chips = "".join(f"<span class='sym-chip'>{html.escape(t)}</span>" for t in node["imports"])
        st.markdown(f"<div style='margin-bottom:0.75rem;'>{chips}</div>", unsafe_allow_html=True)
    else:
        st.caption("None (leaf module or external/stdlib imports only)")

    st.markdown("**Imported By**")
    if node["imported_by"]:
        chips = "".join(f"<span class='sym-chip'>{html.escape(s)}</span>" for s in node["imported_by"])
        st.markdown(f"<div style='margin-bottom:0.75rem;'>{chips}</div>", unsafe_allow_html=True)
    else:
        st.caption("None (entry point or unreferenced module)")

    st.markdown("**Top-Level Symbols**")
    if node["functions_classes"]:
        chips = "".join(
            f"<span class='sym-chip'>{html.escape(sym)}</span>" for sym in node["functions_classes"]
        )
        st.markdown(chips, unsafe_allow_html=True)
    else:
        st.caption("No top-level functions or classes.")


def _render_cycles_tab(analysis: dict) -> None:
    cycles = analysis.get("cycles", [])
    warnings = analysis.get("stats", {}).get("warnings", [])

    st.markdown("**Circular Imports**")
    if not cycles:
        st.success("Zero circular imports detected across internal modules.")
    else:
        for idx, cycle in enumerate(cycles, start=1):
            chain = "  ->  ".join(cycle + [cycle[0]])
            st.markdown(
                f"""
                <div class="cycle-pill">
                    <strong>Cycle #{idx}</strong> &bull; {len(cycle)} files coupled
                    <div class="cycle-chain">{html.escape(chain)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("**Parser & Fetch Diagnostics**")
    if analysis.get("stats", {}).get("truncated"):
        st.warning(
            "Repository file list was capped or truncated by the GitHub tree limit; "
            "shallower package roots were prioritized."
        )
    if warnings:
        for msg in warnings:
            st.warning(msg)
    elif not analysis.get("stats", {}).get("truncated"):
        st.caption("No syntax or fetch warnings recorded.")


def main() -> None:
    if "analysis" not in st.session_state:
        st.session_state.analysis = load_sample_analysis(DEMO_CATALOG[0][1])
        st.session_state.active_source = DEMO_CATALOG[0][0]

    # Clean Sidebar: Optional Settings + How RepoAtlas Works
    with st.sidebar:
        st.subheader("Settings")
        custom_token = st.text_input(
            "Custom GitHub Token (optional)",
            type="password",
            help="Overrides GITHUB_TOKEN env/secrets. Raises rate limit from 60 to 5,000 req/hr.",
        )
        max_files = st.slider(
            "Max Python files",
            min_value=20,
            max_value=120,
            value=60,
            step=10,
        )
        enable_physics = st.toggle(
            "Enable graph physics",
            value=True,
            help="When disabled, the graph stabilizes once and locks nodes in place.",
        )

        st.divider()
        st.markdown("### How RepoAtlas Works")
        st.markdown(
            """
            1. **Fetch Tree:** Pulls `.py` files via the GitHub REST API (skipping tests, docs, and venvs).
            2. **AST Parsing:** Extracts real `import` / `from ... import` statements and top-level symbols using Python's `ast` module.
            3. **Graph & Ranking:** Builds a directed `NetworkX` dependency graph, detects cycles via `simple_cycles`, and ranks **Start Here** files using entry-point signals + PageRank.
            """
        )
        st.caption("100% deterministic static analysis — zero AI guesswork.")

    _render_hero_header(st.session_state.analysis, st.session_state.active_source)

    # Single-row Command Bar
    url_col, btn_col = st.columns([0.82, 0.18], vertical_alignment="bottom")
    with url_col:
        repo_url = st.text_input(
            "GitHub Repository URL",
            placeholder="https://github.com/pallets/flask",
            label_visibility="collapsed",
        )
    with btn_col:
        analyze_clicked = st.button("Analyze Repo", type="primary", use_container_width=True)

    # Compact pill-style 1-click demo buttons directly underneath
    demo_cols = st.columns(len(DEMO_CATALOG))
    for col, (label, filename, count_hint) in zip(demo_cols, DEMO_CATALOG):
        is_active = st.session_state.active_source == label
        prefix = "● " if is_active else ""
        if col.button(f"{prefix}{label} · {count_hint}", use_container_width=True):
            st.session_state.analysis = load_sample_analysis(filename)
            st.session_state.active_source = label
            st.rerun()

    if analyze_clicked:
        effective_token = custom_token.strip() or _get_secret_token()
        try:
            with st.spinner("Fetching Python files and building AST dependency graph..."):
                st.session_state.analysis = analyze_live_repo(
                    repo_url=repo_url,
                    token=effective_token,
                    max_files=max_files,
                )
                st.session_state.active_source = "GitHub Live"
                st.rerun()
        except GitHubFetcherError as exc:
            st.error(str(exc))

    analysis = st.session_state.analysis
    _render_kpi_strip(analysis["stats"])

    # Two-column workspace (~65% / 35%)
    left_col, right_col = st.columns([0.65, 0.35], gap="large")

    with left_col:
        all_folders = sorted({n.get("folder", "root") for n in analysis.get("nodes", [])})
        node_ids = sorted(n["id"] for n in analysis.get("nodes", []))
        repo_key = f"{analysis.get('repo_name')}_{st.session_state.active_source}"

        c_folder, c_focus, c_iso = st.columns([0.46, 0.34, 0.20], vertical_alignment="bottom")
        with c_folder:
            selected_folders = st.multiselect(
                "Filter by Folder",
                options=all_folders,
                default=all_folders,
                key=f"folders_{repo_key}",
            )
        with c_focus:
            focus_choice = st.selectbox(
                "Highlight Module",
                options=["All modules"] + node_ids,
                key=f"focus_{repo_key}",
            )
        with c_iso:
            hide_isolated = st.toggle("Hide isolated", value=False)

        _render_folder_legend(analysis, visible_folders=selected_folders)
        focus_id = None if focus_choice == "All modules" else focus_choice
        graph_html = build_interactive_graph_html(
            analysis=analysis,
            height="620px",
            hide_isolated=hide_isolated,
            focus_node_id=focus_id,
            selected_folders=selected_folders,
            enable_physics=enable_physics,
        )
        st.iframe(graph_html, height=640, width="stretch")

    with right_col:
        r_head, r_dl = st.columns([0.48, 0.52], vertical_alignment="center")
        with r_head:
            st.markdown("#### Onboarding Guide")
        with r_dl:
            slug = analysis.get("repo_name", "repo").split("/")[-1]
            st.download_button(
                label="Download Onboarding Guide (.md)",
                data=_build_onboarding_markdown(analysis),
                file_name=f"{slug}-onboarding-guide.md",
                mime="text/markdown",
                use_container_width=True,
            )

        tab_start, tab_inspect, tab_cycles = st.tabs(
            ["Start Here", "File Inspector", "Cycles & Warnings"]
        )
        with tab_start:
            _render_start_here_tab(analysis)
        with tab_inspect:
            _render_inspector_tab(analysis)
        with tab_cycles:
            _render_cycles_tab(analysis)


if __name__ == "__main__":
    main()
