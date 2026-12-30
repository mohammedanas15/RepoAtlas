"""Helper CLI script to fetch, analyze, and cache any live GitHub repository into samples/."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.github_fetcher import fetch_repo_python_files  # noqa: E402
from src.parser import analyze_codebase  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyze a public GitHub Python repository and save the JSON result to samples/."
    )
    parser.add_argument("repo_url", help="GitHub repository URL (e.g. https://github.com/pallets/flask)")
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="Output JSON path (default: samples/sample_<repo>.json)",
    )
    parser.add_argument("--token", default=None, help="Optional GitHub personal access token")
    parser.add_argument("--max-files", type=int, default=60, help="Maximum Python files to fetch")
    args = parser.parse_args()

    print(f"Fetching Python files from {args.repo_url}...")
    repo_data = fetch_repo_python_files(
        repo_url=args.repo_url,
        token=args.token,
        max_files=args.max_files,
    )

    print(f"Analyzing {len(repo_data['files'])} files from {repo_data['repo_name']}...")
    analysis = analyze_codebase(repo_data)

    if args.output:
        out_path = Path(args.output)
    else:
        repo_slug = repo_data["repo_name"].split("/")[-1].lower().replace("-", "_")
        out_path = ROOT_DIR / "samples" / f"sample_{repo_slug}.json"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(analysis, indent=2), encoding="utf-8")
    print(f"Saved analysis to {out_path}")


if __name__ == "__main__":
    main()
