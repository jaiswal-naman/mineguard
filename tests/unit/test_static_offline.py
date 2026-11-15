"""The page must work without the internet: no script, style or font from another site."""
from __future__ import annotations

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[2] / "app" / "static"


def test_the_page_loads_nothing_from_the_internet():
    for file in STATIC.glob("*.html"):
        html = file.read_text()
        remote = re.findall(r'<(?:script|link)[^>]+(?:src|href)="(https?://[^"]+)"', html)
        assert remote == [], f"{file.name} loads {remote}"
    for file in STATIC.glob("*.css"):
        assert not re.search(r"@import|url\(\s*['\"]?https?://", file.read_text()), file.name


def test_the_page_names_the_project_and_the_guide():
    html = (STATIC / "index.html").read_text()
    assert "MineGuard AI" in html
    assert "Mini project by Naman Jaiswal" in html
    assert "Guided by Prof. Dr. Falguni Sarkar" in html


def test_the_sidebar_has_the_ten_pages_in_order():
    js = (STATIC / "app.js").read_text()
    order = re.findall(r"\['(\w+)', '[^']+'(?:, '[^']+')?\]", js.split("const PAGES = [", 1)[1].split("];", 1)[0])
    assert order == ["dashboard", "alerts", "headcount", "cameras", "settings", "telegram",
                     "features", "usecases", "setup", "about"]
