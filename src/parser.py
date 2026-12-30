"""AST static import parser, NetworkX dependency metrics, cycle detection, and Start-Here ranking."""

from __future__ import annotations

import ast
import itertools
import sys
from pathlib import PurePosixPath

import networkx as nx

STDLIB_MODULES: frozenset[str] = getattr(
    sys,
    "stdlib_module_names",
    frozenset(
        {
            "abc",
            "argparse",
            "ast",
            "asyncio",
            "collections",
            "concurrent",
            "contextlib",
            "copy",
            "csv",
            "dataclasses",
            "datetime",
            "enum",
            "functools",
            "glob",
            "hashlib",
            "http",
            "importlib",
            "inspect",
            "io",
            "itertools",
            "json",
            "logging",
            "math",
            "os",
            "pathlib",
            "pickle",
            "re",
            "shutil",
            "socket",
            "sqlite3",
            "subprocess",
            "sys",
            "tempfile",
            "threading",
            "time",
            "typing",
            "unittest",
            "urllib",
            "uuid",
            "warnings",
        }
    ),
)

ENTRYPOINT_FILENAMES = frozenset(
    {
        "main.py",
        "app.py",
        "cli.py",
        "server.py",
        "run.py",
        "__main__.py",
        "manage.py",
        "wsgi.py",
        "asgi.py",
    }
)


def _short_label(filepath: str) -> str:
    parts = PurePosixPath(filepath).parts
    if len(parts) <= 2:
        return filepath
    return "/".join(parts[-2:])


def _top_folder(filepath: str) -> str:
    if "/" not in filepath:
        return "root"
    return filepath.split("/", 1)[0]


def _raw_dotted(filepath: str) -> str:
    parts = list(PurePosixPath(filepath.strip("/")).parts)
    if not parts:
        return ""
    if parts[-1] == "__init__.py":
        parts = parts[:-1]
    elif parts[-1].endswith(".py"):
        parts[-1] = parts[-1][:-3]
    return ".".join(parts)


def _build_module_index(filepaths: list[str]) -> dict[str, str]:
    """Map dotted module names (including stripped ``src.`` prefix) to repo filepaths."""
    index: dict[str, str] = {}
    for path in sorted(filepaths):
        raw = _raw_dotted(path)
        if raw:
            index.setdefault(raw, path)
            if raw.startswith("src.") and len(raw) > 4:
                index.setdefault(raw[4:], path)
    return index


def _is_main_guard(node: ast.If) -> bool:
    test = node.test
    if not isinstance(test, ast.Compare):
        return False
    if len(test.ops) != 1 or not isinstance(test.ops[0], ast.Eq) or len(test.comparators) != 1:
        return False
    left, right = test.left, test.comparators[0]
    for name_node, const_node in ((left, right), (right, left)):
        if (
            isinstance(name_node, ast.Name)
            and name_node.id == "__name__"
            and isinstance(const_node, ast.Constant)
            and const_node.value == "__main__"
        ):
            return True
    return False


def _extract_ast_info(filepath: str, code: str) -> dict:
    loc = len(code.splitlines())
    try:
        tree = ast.parse(code, filename=filepath)
    except SyntaxError as exc:
        return {
            "loc": loc,
            "imports": [],
            "functions_classes": [],
            "has_main_guard": False,
            "parse_error": f"{filepath}: SyntaxError on line {exc.lineno} ({exc.msg})",
        }

    imports: list[dict] = []
    has_main_guard = False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append({"module": alias.name, "names": (), "level": 0})
        elif isinstance(node, ast.ImportFrom):
            imports.append(
                {
                    "module": node.module or "",
                    "names": tuple(alias.name for alias in node.names),
                    "level": node.level,
                }
            )
        elif isinstance(node, ast.If) and _is_main_guard(node):
            has_main_guard = True

    symbols: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            symbols.append(f"class {node.name}")
        elif isinstance(node, ast.FunctionDef):
            symbols.append(f"def {node.name}")
        elif isinstance(node, ast.AsyncFunctionDef):
            symbols.append(f"async def {node.name}")

    return {
        "loc": loc,
        "imports": imports,
        "functions_classes": symbols,
        "has_main_guard": has_main_guard,
        "parse_error": None,
    }


def _resolve_internal_imports(
    importer_path: str,
    imp: dict,
    module_index: dict[str, str],
) -> list[str]:
    resolved: list[str] = []
    level = imp["level"]
    mod = imp["module"]
    names = imp["names"]

    if level > 0:
        pkg_parts = list(PurePosixPath(importer_path.strip("/")).parts[:-1])
        up = level - 1
        base_parts = pkg_parts[: len(pkg_parts) - up] if up <= len(pkg_parts) else []
        base = ".".join(base_parts)

        if mod:
            target = f"{base}.{mod}" if base else mod
            if target in module_index:
                resolved.append(module_index[target])
            else:
                for name in names:
                    if name == "*":
                        continue
                    cand = f"{target}.{name}"
                    if cand in module_index:
                        resolved.append(module_index[cand])
        else:
            for name in names:
                if name == "*":
                    continue
                cand = f"{base}.{name}" if base else name
                if cand in module_index:
                    resolved.append(module_index[cand])
            if not resolved and base and base in module_index:
                resolved.append(module_index[base])
    else:
        if not mod:
            return []
        top_pkg = mod.split(".")[0]
        if top_pkg in STDLIB_MODULES:
            return []

        if names:
            for name in names:
                if name == "*":
                    continue
                cand = f"{mod}.{name}"
                if cand in module_index:
                    resolved.append(module_index[cand])
            if not resolved and mod in module_index:
                resolved.append(module_index[mod])
        elif mod in module_index:
            resolved.append(module_index[mod])

    # Deduplicate preserving order, excluding self-imports
    seen: set[str] = set()
    unique: list[str] = []
    for target_path in resolved:
        if target_path != importer_path and target_path not in seen:
            seen.add(target_path)
            unique.append(target_path)
    return unique


def _safe_pagerank(graph: nx.DiGraph) -> dict[str, float]:
    n = graph.number_of_nodes()
    if n == 0:
        return {}
    if graph.number_of_edges() == 0:
        return {node: 1.0 / n for node in graph.nodes()}
    try:
        return nx.pagerank(graph, alpha=0.85)
    except Exception:
        damping = 0.85
        ranks = {node: 1.0 / n for node in graph.nodes()}
        for _ in range(40):
            next_ranks = {node: (1.0 - damping) / n for node in graph.nodes()}
            dangling = sum(ranks[node] for node in graph.nodes() if graph.out_degree(node) == 0)
            for node in graph.nodes():
                next_ranks[node] += damping * dangling / n
                out_deg = graph.out_degree(node)
                if out_deg > 0:
                    share = damping * ranks[node] / out_deg
                    for nbr in graph.successors(node):
                        next_ranks[nbr] += share
            ranks = next_ranks
        return ranks


def _canonical_cycle(cycle: list[str]) -> tuple[str, ...]:
    """Rotate a directed cycle so its lexicographically smallest node comes first."""
    min_idx = min(range(len(cycle)), key=lambda idx: cycle[idx])
    rotated = cycle[min_idx:] + cycle[:min_idx]
    return tuple(rotated)


def _rank_start_here(nodes: list[dict], entrypoint_flags: dict[str, bool]) -> list[dict]:
    if not nodes:
        return []

    scored: list[tuple[float, str, dict, str, str]] = []
    for node in nodes:
        filepath = node["id"]
        filename = PurePosixPath(filepath).name.lower()
        is_named_entry = filename in ENTRYPOINT_FILENAMES
        has_guard = entrypoint_flags.get(filepath, False)
        is_entry = is_named_entry or has_guard
        is_init = filename == "__init__.py"

        score = (
            (node["pagerank"] * 60.0)
            + (node["in_degree"] * 3.5)
            + (node["out_degree"] * 1.8)
            + min(len(node["functions_classes"]), 10) * 0.35
        )
        if is_named_entry:
            score += 38.0
        elif has_guard:
            score += 24.0

        # Shallow files are easier architectural anchors than deeply nested leaves
        depth = filepath.count("/")
        score += max(0, 3 - depth) * 0.8

        # Demote tiny __init__.py files that only re-export or are empty
        if is_init and node["loc"] < 15 and not node["functions_classes"]:
            score -= 6.0

        if is_entry:
            role = "Entry Point"
            if node["imports"]:
                sample_deps = ", ".join(node["imports"][:3])
                more = f" (+{len(node['imports']) - 3} more)" if len(node["imports"]) > 3 else ""
                reason = (
                    f"Application entry point that wires into {len(node['imports'])} "
                    f"internal module(s): {sample_deps}{more}."
                )
            else:
                reason = "Primary application entry point (`__main__` / runner file)."
        elif node["in_degree"] >= 2:
            role = "Core Hub"
            reason = (
                f"Central dependency imported by {node['in_degree']} module(s) "
                f"(PageRank {node['pagerank']:.3f})."
            )
        elif node["out_degree"] >= 2:
            role = "Orchestrator"
            reason = (
                f"Coordinates {node['out_degree']} internal module(s) with "
                f"{len(node['functions_classes'])} top-level symbol(s)."
            )
        else:
            role = "Key Module"
            reason = (
                f"Core building block ({node['loc']} LOC, "
                f"{len(node['functions_classes'])} top-level symbol(s))."
            )

        scored.append((round(score, 3), filepath, node, role, reason))

    # Deterministic tie-breaking: highest score, then lowest depth, then alphabetical path
    scored.sort(key=lambda item: (-item[0], item[1].count("/"), item[1]))

    ranked: list[dict] = []
    for idx, (score, filepath, node, role, reason) in enumerate(scored[:5], start=1):
        ranked.append(
            {
                "rank": idx,
                "id": filepath,
                "label": node["label"],
                "folder": node["folder"],
                "role": role,
                "score": score,
                "reason": reason,
                "loc": node["loc"],
                "in_degree": node["in_degree"],
                "out_degree": node["out_degree"],
                "functions_classes": node["functions_classes"][:8],
            }
        )
    return ranked


def analyze_codebase(repo_data: dict) -> dict:
    """Analyze Python files using AST, build a NetworkX dependency graph, and rank onboarding files.

    Returns a 100% JSON-serializable dict:
        ``{"repo_name": str, "default_branch": str, "stats": {...}, "nodes": [...],
        "edges": [...], "start_here": [...], "cycles": [...]}``
    """
    repo_name = repo_data.get("repo_name", "unknown/repo")
    default_branch = repo_data.get("default_branch", "main")
    files: dict[str, str] = repo_data.get("files", {})
    total_py_files = int(repo_data.get("total_py_files", len(files)))
    truncated = bool(repo_data.get("truncated", False))

    filepaths = sorted(files.keys())
    module_index = _build_module_index(filepaths)

    parsed_files: dict[str, dict] = {}
    parse_warnings: list[str] = []
    entrypoint_flags: dict[str, bool] = {}

    graph = nx.DiGraph()
    for path in filepaths:
        info = _extract_ast_info(path, files[path])
        parsed_files[path] = info
        entrypoint_flags[path] = info["has_main_guard"]
        if info["parse_error"]:
            parse_warnings.append(info["parse_error"])
        graph.add_node(path)

    for path in filepaths:
        for imp in parsed_files[path]["imports"]:
            targets = _resolve_internal_imports(path, imp, module_index)
            for target in targets:
                if target in graph and not graph.has_edge(path, target):
                    graph.add_edge(path, target)

    pageranks = _safe_pagerank(graph)

    # Detect circular dependencies deterministically via nx.simple_cycles (capped at 10)
    raw_cycles: set[tuple[str, ...]] = set()
    for cycle in itertools.islice(nx.simple_cycles(graph), 250):
        if len(cycle) >= 2:
            raw_cycles.add(_canonical_cycle(cycle))
    sorted_cycles = sorted(raw_cycles, key=lambda c: (len(c), c))[:10]
    cycles_list = [list(c) for c in sorted_cycles]

    nodes: list[dict] = []
    for path in filepaths:
        info = parsed_files[path]
        nodes.append(
            {
                "id": path,
                "label": _short_label(path),
                "folder": _top_folder(path),
                "loc": info["loc"],
                "in_degree": int(graph.in_degree(path)),
                "out_degree": int(graph.out_degree(path)),
                "pagerank": round(float(pageranks.get(path, 0.0)), 6),
                "imports": sorted(graph.successors(path)),
                "imported_by": sorted(graph.predecessors(path)),
                "functions_classes": info["functions_classes"],
            }
        )

    edges = [
        {"source": u, "target": v}
        for u, v in sorted(graph.edges(), key=lambda e: (e[0], e[1]))
    ]

    start_here = _rank_start_here(nodes, entrypoint_flags)

    core_hub_node = None
    if nodes:
        core_hub_node = max(
            nodes,
            key=lambda n: (n["in_degree"], n["pagerank"], -n["id"].count("/"), n["loc"]),
        )["id"]

    stats = {
        "total_py_files": total_py_files,
        "analyzed_files": len(files),
        "internal_dependencies": len(edges),
        "core_hub": core_hub_node,
        "circular_imports_count": len(cycles_list),
        "truncated": truncated,
        "warnings": parse_warnings,
    }

    return {
        "repo_name": repo_name,
        "default_branch": default_branch,
        "stats": stats,
        "nodes": nodes,
        "edges": edges,
        "start_here": start_here,
        "cycles": cycles_list,
    }
