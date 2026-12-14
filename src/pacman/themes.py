"""Colour themes shared by the arcade, the stats card and the static profile cards.

Every generated asset exists in a ``dark`` and a ``light`` variant. The README
chooses between them with ``<picture>`` + ``prefers-color-scheme``, which GitHub
maps to the viewer's GitHub appearance setting.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    name: str
    background: str
    surface: str
    border: str
    text: str
    muted: str
    faint: str
    accent: str
    accent_strong: str
    # Contribution intensity, index 0 (no contributions) .. 4 (highest quartile)
    levels: tuple[str, str, str, str, str]
    eaten: str
    pacman: str
    pellet: str
    frightened: str
    frightened_flash: str
    wall: str
    coin: str


DARK = Theme(
    name="dark",
    background="#111418",
    surface="#161a20",
    border="#262c35",
    text="#e8ecef",
    muted="#9aa4ae",
    faint="#5c6670",
    accent="#34d399",
    accent_strong="#10b981",
    levels=("#1c2128", "#064e3b", "#047857", "#10b981", "#6ee7b7"),
    eaten="#191d23",
    pacman="#facc15",
    pellet="#fde68a",
    frightened="#2f5bea",
    frightened_flash="#f1f5f9",
    wall="#3b5bfd",
    coin="#fde68a",
)

LIGHT = Theme(
    name="light",
    background="#fbfaf7",
    surface="#ffffff",
    border="#e5e2db",
    text="#1f2328",
    muted="#5b636b",
    faint="#9aa1a8",
    accent="#059669",
    accent_strong="#047857",
    levels=("#ebedef", "#a7f3d0", "#5fd3a5", "#10b981", "#047857"),
    eaten="#f2f1ee",
    pacman="#f2b705",
    pellet="#d97706",
    frightened="#2f5bea",
    frightened_flash="#ffffff",
    wall="#2f4ad0",
    coin="#b45309",
)

THEMES: dict[str, Theme] = {"dark": DARK, "light": LIGHT}

# Classic arcade ghost colours (identical in both themes).
GHOST_COLOURS = {
    "blinky": "#ef4444",
    "pinky": "#f472b6",
    "inky": "#22d3ee",
    "clyde": "#fb923c",
}

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Inter', Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, 'SFMono-Regular', 'JetBrains Mono', Menlo, Consolas, monospace"
