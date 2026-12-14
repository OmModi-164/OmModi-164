"""Checks on README.md and the workflows: broken references, pins, permissions, secrets."""

import re
from html.parser import HTMLParser
from pathlib import Path

import yaml

from pacman.config import OUTPUT_FILES
from pacman.themes import THEMES

ROOT = Path(__file__).resolve().parents[1]
README = (ROOT / "README.md").read_text(encoding="utf-8")
RAW = "https://raw.githubusercontent.com/OmModi-164/OmModi-164/"


def test_readme_main_assets_exist():
    refs = re.findall(RAW + r"main/([^\"\s]+)", README)
    assert refs
    for ref in set(refs):
        assert (ROOT / ref).is_file(), f"README references missing file {ref}"


def test_readme_output_assets_match_generator():
    refs = set(re.findall(RAW + r"output/([^\"\s]+)", README))
    produced = {f.format(theme=t) for f in OUTPUT_FILES.values() for t in THEMES}
    assert refs == produced


def test_every_picture_has_both_themes_and_alt_text():
    class P(HTMLParser):
        def __init__(self):
            super().__init__()
            self.stack, self.pictures, self.cur = [], [], None

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag not in ("source", "img", "br"):
                self.stack.append(tag)
            if tag == "picture":
                self.cur = {"sources": [], "img": None}
            elif tag == "source" and self.cur is not None:
                self.cur["sources"].append(a.get("media"))
            elif tag == "img" and self.cur is not None:
                self.cur["img"] = a

        def handle_endtag(self, tag):
            if tag in ("source", "img", "br"):
                return
            assert self.stack and self.stack[-1] == tag, f"unbalanced </{tag}>"
            self.stack.pop()
            if tag == "picture":
                self.pictures.append(self.cur)
                self.cur = None

    p = P()
    p.feed(README)
    assert not p.stack, f"unclosed tags: {p.stack}"
    assert len(p.pictures) >= 10
    for pic in p.pictures:
        assert sorted(pic["sources"]) == ["(prefers-color-scheme: dark)", "(prefers-color-scheme: light)"]
        assert pic["img"] and pic["img"].get("alt")


def test_readme_links_and_no_third_party_stats():
    for url in (
        "https://linkedin.com/in/om-modi-connect",
        "mailto:om.modi.info@gmail.com",
        "https://instagram.com/ommodi_164",
        "https://github.com/OmModi-164",
        "https://github.com/settings/appearance",
    ):
        assert f'href="{url}"' in README
    for host in ("vercel.app", "demolab.com", "shields.io", "<script"):
        assert host not in README


def _workflow(name):
    data = yaml.safe_load((ROOT / ".github" / "workflows" / name).read_text())
    data["on"] = data.pop(True, data.get("on"))  # YAML 1.1 reads `on` as True
    return data


def test_workflows_are_pinned_scoped_and_bounded():
    for name in ("pacman.yml", "validation.yml"):
        wf = _workflow(name)
        assert "permissions" in wf and "concurrency" in wf
        for job in wf["jobs"].values():
            assert job["timeout-minutes"] <= 15
            for step in job["steps"]:
                if "uses" in step:
                    assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", step["uses"]), step["uses"]


def test_pacman_workflow_schedule_and_dispatch():
    wf = _workflow("pacman.yml")
    assert wf["permissions"] == {"contents": "write"}
    assert "workflow_dispatch" in wf["on"]
    (cron,) = [s["cron"] for s in wf["on"]["schedule"]]
    fields = cron.split()
    assert len(fields) == 5 and fields[2:] == ["*", "*", "*"]
    run = "\n".join(s.get("run", "") for s in wf["jobs"]["build"]["steps"])
    assert "git push --force origin output" in run and "main" not in run.split("git push")[1]
    for pattern in OUTPUT_FILES.values():
        assert pattern.replace("{theme}", "*") in run


def test_no_hardcoded_secrets():
    pattern = re.compile(r"(ghp_|github_pat_|gho_)[A-Za-z0-9_]{20,}")
    for path in ROOT.rglob("*"):
        if path.is_file() and ".git" not in path.parts and path.suffix in {".py", ".yml", ".md", ".txt", ".svg"}:
            assert not pattern.search(path.read_text(encoding="utf-8", errors="ignore")), path
