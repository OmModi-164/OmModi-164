"""Command line entry point.

    PYTHONPATH=src python -m pacman --user OmModi-164 --out dist

Reads GITHUB_TOKEN from the environment. ``--input`` renders from a saved
GraphQL response instead (used by tests; never by the deploy workflow).
"""

from __future__ import annotations

import argparse
import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from .config import OUTPUT_FILES, ArcadeConfig
from .contribution_data import ContributionDataError, compute_metrics, load_profile, load_profile_file
from .activity import render_activity
from .highlights import render_highlights
from .stats import render_stats
from .svg_generator import render_arcade
from .themes import THEMES

MAX_BYTES = 400_000


def validate_svg(text: str, name: str) -> None:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise SystemExit(f"{name}: invalid SVG XML: {exc}") from exc
    if not root.tag.endswith("svg"):
        raise SystemExit(f"{name}: root element is not <svg>")
    lowered = text.lower()
    if "<script" in lowered or "javascript:" in lowered:
        raise SystemExit(f"{name}: contains script content")
    if len(text.encode()) > MAX_BYTES:
        raise SystemExit(f"{name}: {len(text.encode()):,} bytes exceeds {MAX_BYTES:,}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pacman")
    ap.add_argument("--user", required=True, help="GitHub login")
    ap.add_argument("--out", required=True, help="output directory")
    ap.add_argument("--input", help="render from a saved GraphQL JSON response instead of the API")
    ap.add_argument("--exclude-repo", help="repository excluded from language stats (default: the profile repo)")
    args = ap.parse_args(argv)

    exclude = args.exclude_repo or args.user
    try:
        if args.input:
            profile = load_profile_file(args.input, exclude_repo=exclude)
        else:
            profile = load_profile(args.user, os.environ.get("GITHUB_TOKEN", ""), exclude_repo=exclude,
                                   warn=lambda msg: print(f"::warning title=Activity data::{msg}", file=sys.stderr))
    except ContributionDataError as exc:
        print(f"::error title=Contribution data::{exc}", file=sys.stderr)
        return 1

    metrics = compute_metrics(profile.calendar)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = ArcadeConfig()
    written = []
    for theme in THEMES.values():
        for kind, svg in (
            ("arcade", render_arcade(profile.calendar, theme, profile.login, cfg)),
            ("stats", render_stats(profile, metrics, theme)),
            ("activity", render_activity(profile, theme)),
            ("highlights", render_highlights(profile, metrics, theme)),
        ):
            name = OUTPUT_FILES[kind].format(theme=theme.name)
            validate_svg(svg, name)
            (out / name).write_text(svg, encoding="utf-8")
            written.append((name, len(svg.encode())))

    lines = [
        f"### Pac-Man arcade for {profile.login}",
        "",
        f"- Calendar: {profile.calendar.days[0].date} to {profile.calendar.days[-1].date}",
        f"- Contributions: {metrics.total:,} over {metrics.active_days} active days",
        f"- Current streak: {metrics.current_streak} · longest: {metrics.longest_streak}",
        f"- Coding habits: {len(profile.commit_times)} commits analysed"
        + ("" if profile.habits_known else " (commit times unavailable this run)"),
        f"- Recent activity: {len(profile.events)} events" + ("" if profile.events_known else " (unavailable this run)"),
        "",
        "| File | Size |",
        "|---|---|",
        *[f"| `{n}` | {b / 1024:.1f} KB |" for n, b in written],
    ]
    print("\n".join(lines))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
