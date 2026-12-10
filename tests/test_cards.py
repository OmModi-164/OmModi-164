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
