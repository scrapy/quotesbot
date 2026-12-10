"""E3: live smoke test against the real quotes.toscrape.com.

Skipped by default (see pytest.ini). Run with: pytest -m live
Each spider fetches only the first page, bypasses the HTTP cache, and writes
to a temporary database, so it never touches quotes.db.
"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.mark.live
@pytest.mark.parametrize("spider_name", ["toscrape-css", "toscrape-xpath"])
def test_live_first_page(spider_name, tmp_path):
    out_file = tmp_path / "out.json"
    db_file = tmp_path / "live.db"
    result = subprocess.run(
        [
            sys.executable, "-m", "scrapy", "crawl", spider_name,
            "-O", str(out_file),
            "-s", "CLOSESPIDER_PAGECOUNT=1",
            "-s", "HTTPCACHE_ENABLED=False",
            "-s", f"SQLITE_DB_PATH={db_file}",
        ],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr[-2000:]

    items = json.loads(out_file.read_text())
    assert len(items) >= 10, "the first page has 10 quotes"
    for item in items:
        assert item["text"] and item["author"]
        assert isinstance(item["tags"], list)
        assert not item["text"].startswith("“"), "CleanQuotePipeline should strip curly quotes"

    conn = sqlite3.connect(db_file)
    try:
        assert conn.execute("SELECT COUNT(*) FROM quotes").fetchone()[0] == len(items)
    finally:
        conn.close()
