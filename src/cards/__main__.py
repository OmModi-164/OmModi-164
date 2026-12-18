"""Regenerate the static profile cards.

    PYTHONPATH=src python -m cards            # write assets/cards/*.svg
    PYTHONPATH=src python -m cards --check    # fail if committed cards are stale
"""

from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from pacman.themes import THEMES

from .render import all_cards

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "cards"


def build() -> dict[str, str]:
    files = {}
    for theme in THEMES.values():
        for name, svg in all_cards(theme).items():
            ET.fromstring(svg)  # raises on invalid XML
            files[f"{name}-{theme.name}.svg"] = svg
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="cards")
    ap.add_argument("--check", action="store_true", help="verify committed cards match the source")
    args = ap.parse_args(argv)
    files = build()
    if args.check:
        stale = [n for n, svg in files.items() if not (OUT / n).exists() or (OUT / n).read_text(encoding="utf-8").rstrip("\n") != svg.rstrip("\n")]
        extra = sorted(p.name for p in OUT.glob("*.svg") if p.name not in files)
        if stale or extra:
            print("Stale cards:", ", ".join(stale) or "-", "| Unexpected:", ", ".join(extra) or "-")
            print("Run: PYTHONPATH=src python -m cards")
            return 1
        print(f"{len(files)} cards up to date")
        return 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name, svg in files.items():
        (OUT / name).write_text(svg, encoding="utf-8")
    print(f"Wrote {len(files)} cards to {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
