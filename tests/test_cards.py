import xml.etree.ElementTree as ET

from cards.__main__ import main as cards_main
from cards.content import LINKS
from cards.render import EMPTY_PATH, all_cards, puzzle_frames
from pacman.themes import THEMES


def test_cards_are_valid_and_script_free():
    for theme in THEMES.values():
        cards = all_cards(theme)
        assert {f"btn-{k}" for k in LINKS} <= set(cards)
        for name, svg in cards.items():
            root = ET.fromstring(svg)
            assert root.attrib.get("viewBox"), name
            assert "<script" not in svg and "http" not in svg.replace("http://www.w3.org/2000/svg", ""), name


def test_puzzle_starts_scrambled_and_ends_solved():
    frames = puzzle_frames()
    assert len(frames) == 8
    scrambled = sum(1 for home, f in frames.items() if f[0][1] != home)
    assert scrambled >= 4
    for home, f in frames.items():
        assert f[-1][1] == home
        times = [t for t, _ in f]
        assert times == sorted(times)
        # Tiles only ever slide one cell at a time.
        for (_, a), (_, b) in zip(f, f[1:]):
            assert abs(a[0] - b[0]) + abs(a[1] - b[1]) <= 1
    assert len(EMPTY_PATH) - 1 == sum(len(f) - 2 for f in frames.values()) // 2


def test_committed_cards_match_source():
    assert cards_main(["--check"]) == 0


def test_resume_cards_carry_the_resume_facts():
    cards = all_cards(THEMES["dark"])
    assert {"impact", "experience", "education"} <= set(cards)
    for fact in ("1,800+", "3–5%", "~40%", "200+", "10,000+"):
        assert fact in cards["impact"]
    for company in ("Xanadu Reality", "LiquidMind AI Ltd", "Imagine PowerTree Ltd"):
        assert company in cards["experience"]
    for item in ("PGDM", "IITRAM", "IIM Mumbai", "Accenture", "Udemy"):
        assert item in cards["education"]


def test_new_resume_cards():
    for theme in THEMES.values():
        cards = all_cards(theme)
        assert "journey" not in cards
        for fact in ("3–5%", "5+", "~40%", "200+", "Improved Customer Retention"):
            assert fact in cards["achievements"]
        for item in ("Strategy Development", "Stakeholder Management", "KPI Monitoring"):
            assert item in cards["competencies"]


def test_stack_card_tiers():
    from cards.content import STACK, STACK_METHODS

    for theme in THEMES.values():
        svg = all_cards(theme)["stack"]
        ET.fromstring(svg)
        for tier, _, items in STACK:
            assert tier in svg
            for _, name, _ in items:
                assert name in svg
        for m in STACK_METHODS:
            assert m in svg


def test_typing_headline_loops_through_every_line():
    from cards.content import TYPING
    from cards.render import typing_timeline

    loop, slots = typing_timeline()
    assert len(slots) == len(TYPING) and slots[-1][3] < loop
    for (start, typed, erase, end), nxt in zip(slots, slots[1:] + [(loop,)]):
        assert start < typed < erase < end <= nxt[0]
    svg = all_cards(THEMES["dark"])["typing"]
    ET.fromstring(svg)
    for line in TYPING:
        assert line.replace("&", "&amp;") in svg


def test_readme_navigation_links_resolve():
    import pathlib
    import re

    readme = (pathlib.Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")

    def slug(t):
        return re.sub(r"[^\w\- ]", "", t.lower()).replace(" ", "-")

    anchors = {slug(h) for h in re.findall(r"(?m)^### (.+)$", readme)}
    links = re.findall(r'href="#([^"]+)"', readme)
    assert links and set(links) <= anchors
    assert readme.count("<details>") == readme.count("</details>")
