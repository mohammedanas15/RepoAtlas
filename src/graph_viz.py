"""Interactive PyVis HTML dependency graph generator."""

from __future__ import annotations

import json

from pyvis.network import Network

FOLDER_PALETTE = [
    "#38bdf8",  # sky
    "#a78bfa",  # violet
    "#34d399",  # emerald
    "#fb923c",  # orange
    "#f472b6",  # pink
    "#2dd4bf",  # teal
    "#818cf8",  # indigo
    "#fbbf24",  # amber
    "#60a5fa",  # blue
    "#a3e635",  # lime
]

START_HERE_BORDER = "#facc15"
CYCLE_EDGE_COLOR = "#f85149"
DEFAULT_EDGE_COLOR = "rgba(148, 163, 184, 0.36)"
HIGHLIGHT_EDGE_COLOR = "#38bdf8"
CANVAS_BG = "#0b0f17"

_CANVAS_INJECT_CSS = """
<style>
  html, body {
    margin: 0 !important;
    padding: 0 !important;
    background-color: #0b0f17 !important;
    overflow: hidden !important;
    font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  }
  .card {
    border: 1px solid #263042 !important;
    border-radius: 12px !important;
    background-color: #0b0f17 !important;
    margin: 0 !important;
    padding: 0 !important;
    overflow: hidden !important;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.03), 0 10px 26px rgba(0, 0, 0, 0.35);
  }
  #mynetwork {
    border: none !important;
    border-radius: 12px !important;
    background-color: #0b0f17 !important;
    background-image: radial-gradient(rgba(148, 163, 184, 0.16) 1px, transparent 1px) !important;
    background-size: 20px 20px !important;
    box-sizing: border-box !important;
  }
  div.vis-tooltip {
    background-color: #11161f !important;
    color: #f1f5f9 !important;
    border: 1px solid #263042 !important;
    border-radius: 8px !important;
    padding: 9px 12px !important;
    font-family: "JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, monospace !important;
    font-size: 12px !important;
    line-height: 1.5 !important;
    box-shadow: 0 12px 30px rgba(0, 0, 0, 0.6) !important;
    white-space: pre-line !important;
  }
  .atlas-canvas-hint {
    position: fixed;
    bottom: 12px;
    right: 14px;
    padding: 4px 10px;
    border-radius: 999px;
    background: rgba(17, 22, 31, 0.88);
    border: 1px solid #263042;
    color: #94a3b8;
    font-size: 11px;
    letter-spacing: 0.01em;
    pointer-events: none;
    backdrop-filter: blur(6px);
  }
</style>
"""

_CANVAS_HINT_HTML = (
    '<div class="atlas-canvas-hint">Scroll to zoom &bull; Drag to pan &bull; Hover node for metrics</div>'
)


def get_folder_color_map(analysis: dict) -> dict[str, str]:
    """Deterministically assign a hex color to each top-level folder in ``analysis``."""
    folders = sorted({node.get("folder", "root") for node in analysis.get("nodes", [])})
    return {
        folder: FOLDER_PALETTE[idx % len(FOLDER_PALETTE)]
        for idx, folder in enumerate(folders)
    }


def _build_cycle_edge_set(cycles: list[list[str]]) -> set[tuple[str, str]]:
    cycle_edges: set[tuple[str, str]] = set()
    for cycle in cycles:
        n = len(cycle)
        if n < 2:
            continue
        for i in range(n):
            cycle_edges.add((cycle[i], cycle[(i + 1) % n]))
    return cycle_edges


def build_interactive_graph_html(
    analysis: dict,
    height: str = "620px",
    hide_isolated: bool = False,
    focus_node_id: str | None = None,
    selected_folders: list[str] | None = None,
    enable_physics: bool = True,
) -> str:
    """Build and return a self-contained PyVis HTML graph without writing temp files."""
    nodes = analysis.get("nodes", [])
    edges = analysis.get("edges", [])
    start_here_ids = {item["id"] for item in analysis.get("start_here", [])}
    cycle_edges = _build_cycle_edge_set(analysis.get("cycles", []))
    folder_colors = get_folder_color_map(analysis)

    allowed_folders = set(selected_folders) if selected_folders is not None else None
    folder_filtered_nodes = [
        node
        for node in nodes
        if allowed_folders is None or node.get("folder", "root") in allowed_folders
    ]
    folder_filtered_ids = {node["id"] for node in folder_filtered_nodes}

    connected_ids: set[str] = set()
    for edge in edges:
        if edge["source"] in folder_filtered_ids and edge["target"] in folder_filtered_ids:
            connected_ids.add(edge["source"])
            connected_ids.add(edge["target"])

    visible_nodes = [
        node
        for node in folder_filtered_nodes
        if not hide_isolated or node["id"] in connected_ids or node["id"] == focus_node_id
    ]
    visible_ids = {node["id"] for node in visible_nodes}
    visible_edges = [
        edge
        for edge in edges
        if edge["source"] in visible_ids and edge["target"] in visible_ids
    ]

    if not visible_nodes:
        return (
            f"<div style='height:{height};display:flex;align-items:center;justify-content:center;"
            "background-color:#0b0f17;background-image:radial-gradient(rgba(148,163,184,0.14) 1px,transparent 1px);"
            "background-size:20px 20px;color:#94a3b8;border:1px solid #263042;border-radius:12px;"
            "font-family:Inter,system-ui,sans-serif;font-size:14px;'>"
            "No Python modules match the current folder/isolation filters.</div>"
        )

    net = Network(
        height=height,
        width="100%",
        directed=True,
        bgcolor=CANVAS_BG,
        font_color="#f8fafc",
    )

    max_pr = max((float(n.get("pagerank", 0.0)) for n in visible_nodes), default=0.01) or 0.01

    focus_neighbors: set[str] = set()
    if focus_node_id and focus_node_id in visible_ids:
        focus_neighbors.add(focus_node_id)
        for edge in visible_edges:
            if edge["source"] == focus_node_id:
                focus_neighbors.add(edge["target"])
            elif edge["target"] == focus_node_id:
                focus_neighbors.add(edge["source"])

    has_active_focus = bool(focus_neighbors)

    for node in visible_nodes:
        node_id = node["id"]
        folder = node.get("folder", "root")
        fill_color = folder_colors.get(folder, FOLDER_PALETTE[0])
        is_start_here = node_id in start_here_ids
        is_focused = node_id == focus_node_id
        dimmed = has_active_focus and node_id not in focus_neighbors

        norm_pr = float(node.get("pagerank", 0.0)) / max_pr
        in_deg = int(node.get("in_degree", 0))
        out_deg = int(node.get("out_degree", 0))
        size = 15 + round(norm_pr * 22) + min(in_deg, 6) * 2
        if is_start_here:
            size += 4
        if is_focused:
            size += 6

        symbols = node.get("functions_classes", [])
        top_symbols = ", ".join(symbols[:5]) if symbols else "None"
        if len(symbols) > 5:
            top_symbols += f" (+{len(symbols) - 5} more)"

        badge = "[START HERE] " if is_start_here else ""
        tooltip = (
            f"{badge}{node_id}\n"
            f"Folder: {folder} | LOC: {node.get('loc', 0)}\n"
            f"Imports: {out_deg} | Imported by: {in_deg}\n"
            f"Top symbols: {top_symbols}"
        )

        border_color = (
            "#ffffff"
            if is_focused
            else (START_HERE_BORDER if is_start_here else "#1e293b")
        )
        node_bg = "rgba(100, 116, 139, 0.22)" if dimmed else fill_color
        font_color = "#475569" if dimmed else ("#fef08a" if is_start_here else "#f8fafc")

        net.add_node(
            node_id,
            label=node.get("label", node_id),
            title=tooltip,
            size=size,
            shape="dot",
            borderWidth=4 if (is_start_here or is_focused) else 2,
            shadow={
                "enabled": not dimmed,
                "color": "rgba(0, 0, 0, 0.65)",
                "size": 12,
                "x": 0,
                "y": 3,
            },
            color={
                "background": node_bg,
                "border": border_color,
                "highlight": {"background": fill_color, "border": "#ffffff"},
                "hover": {"background": fill_color, "border": "#ffffff"},
            },
            font={
                "size": 13 if not is_start_here else 14,
                "color": font_color,
                "face": "Inter, system-ui, -apple-system, sans-serif",
                "strokeWidth": 3.5,
                "strokeColor": CANVAS_BG,
            },
        )

    for edge in visible_edges:
        src = edge["source"]
        dst = edge["target"]
        is_cycle = (src, dst) in cycle_edges
        is_focus_edge = has_active_focus and (src == focus_node_id or dst == focus_node_id)
        dimmed_edge = has_active_focus and not is_focus_edge

        if is_cycle:
            edge_color = CYCLE_EDGE_COLOR
            width = 2.6
        elif is_focus_edge:
            edge_color = HIGHLIGHT_EDGE_COLOR
            width = 2.3
        elif dimmed_edge:
            edge_color = "rgba(71, 85, 105, 0.14)"
            width = 0.8
        else:
            edge_color = {
                "color": DEFAULT_EDGE_COLOR,
                "highlight": HIGHLIGHT_EDGE_COLOR,
                "hover": HIGHLIGHT_EDGE_COLOR,
            }
            width = 1.3

        net.add_edge(
            src,
            dst,
            color=edge_color,
            width=width,
            arrows={"to": {"enabled": True, "scaleFactor": 0.55}},
            title=f"{src} -> {dst}" + (" (circular import)" if is_cycle else ""),
            smooth={"type": "curvedCW", "roundness": 0.14} if is_cycle else {"type": "dynamic"},
        )

    options = {
        "physics": {
            "enabled": True,
            "solver": "barnesHut",
            "barnesHut": {
                "gravitationalConstant": -4400,
                "centralGravity": 0.28,
                "springLength": 140,
                "springConstant": 0.045,
                "damping": 0.22,
                "avoidOverlap": 0.38,
            },
            "stabilization": {
                "enabled": True,
                "iterations": 150,
                "updateInterval": 25,
            },
        },
        "interaction": {
            "hover": True,
            "navigationButtons": False,
            "keyboard": False,
            "tooltipDelay": 90,
        },
    }
    net.set_options(json.dumps(options))
    html = net.generate_html(notebook=False)

    if not enable_physics:
        freeze_hook = (
            'network.once("stabilizationIterationsDone", function () { '
            'network.setOptions({ physics: false }); });\n'
            "return network;"
        )
        html = html.replace("return network;", freeze_hook, 1)

    if "</head>" in html:
        html = html.replace("</head>", f"{_CANVAS_INJECT_CSS}</head>", 1)
    if "</body>" in html:
        html = html.replace("</body>", f"{_CANVAS_HINT_HTML}</body>", 1)
    return html
