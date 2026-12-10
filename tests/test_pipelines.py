"""Pipeline tests. No network; the database is a temporary file per test."""
import json
import sqlite3
from types import SimpleNamespace

import pytest
import scrapy
from scrapy.exceptions import DropItem
from scrapy.settings import Settings

from quotesbot.pipelines import CleanQuotePipeline, DedupPipeline, SQLitePipeline


@pytest.fixture
def spider():
    return scrapy.Spider(name="test")


def quote(text="“A quote.”", author="Someone", tags=("a", "b")):
    return {"text": text, "author": author, "tags": list(tags)}


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")


def rows(db_path):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute("SELECT text, author, tags FROM quotes ORDER BY id").fetchall()
    finally:
        conn.close()


def save(db_path, spider, *items):
    """Run items through SQLitePipeline as one spider run."""
    pipeline = SQLitePipeline(db_path)
    pipeline.open_spider(spider)
    try:
        for item in items:
            pipeline.process_item(item, spider)
    finally:
        pipeline.close_spider(spider)


# --- CleanQuotePipeline -----------------------------------------------------

# B2 (edge)
def test_clean_keeps_inner_curly_quotes(spider):
    item = quote("“He said “hello” to me.”")
    assert CleanQuotePipeline().process_item(item, spider)["text"] == "He said “hello” to me."


# B4 (edge)
def test_clean_leaves_text_without_curly_quotes_unchanged(spider):
    item = quote("Plain text, no quotes.")
    assert CleanQuotePipeline().process_item(item, spider)["text"] == "Plain text, no quotes."


# Whitespace inside the curly quotes must go too (site has "“… equally. ”")
def test_clean_strips_whitespace_inside_curly_quotes(spider):
    item = quote("“I hate everyone equally. ”")
    assert CleanQuotePipeline().process_item(item, spider)["text"] == "I hate everyone equally."


# B5 (edge)
def test_clean_drops_item_with_no_text(spider):
    with pytest.raises(DropItem):
        CleanQuotePipeline().process_item(quote(text=None), spider)


# B6 (edge)
def test_clean_drops_whitespace_only_author(spider):
    with pytest.raises(DropItem):
        CleanQuotePipeline().process_item(quote(author="   "), spider)


# --- DedupPipeline ----------------------------------------------------------

# C2 (major)
def test_dedup_drops_repeated_text(spider):
    pipeline = DedupPipeline()
    pipeline.open_spider(spider)
    pipeline.process_item(quote("Same text"), spider)
    with pytest.raises(DropItem):
        pipeline.process_item(quote("Same text"), spider)


# C3 (edge)
def test_dedup_forgets_seen_quotes_on_new_run(spider):
    pipeline = DedupPipeline()
    pipeline.open_spider(spider)
    pipeline.process_item(quote("Same text"), spider)
    pipeline.open_spider(spider)  # a new spider run
    assert pipeline.process_item(quote("Same text"), spider)["text"] == "Same text"


# C4 (edge) - records current behavior: duplicates are judged by text only.
def test_dedup_drops_same_text_even_with_different_author(spider):
    pipeline = DedupPipeline()
    pipeline.open_spider(spider)
    pipeline.process_item(quote("Same text", author="First"), spider)
    with pytest.raises(DropItem):
        pipeline.process_item(quote("Same text", author="Second"), spider)


# --- SQLitePipeline ---------------------------------------------------------

# D3 (major)
def test_sqlite_saving_same_quote_twice_updates_one_row(db_path, spider):
    save(db_path, spider, quote("Same text", "Old Author", ["old"]))
    save(db_path, spider, quote("Same text", "New Author", ["new", "tags"]))
    assert rows(db_path) == [("Same text", "New Author", '["new", "tags"]')]


# D5 (edge)
def test_sqlite_stores_empty_tags_as_empty_json_list(db_path, spider):
    save(db_path, spider, quote(tags=()))
    (_, _, tags), = rows(db_path)
    assert tags == "[]"
    assert json.loads(tags) == []


# D6 (edge)
def test_sqlite_stores_non_english_text(db_path, spider):
    item = quote("Ça va — naïve café 人生", "Gabriel García Márquez", ["jalapeño", "人生"])
    save(db_path, spider, item)
    (text, author, tags), = rows(db_path)
    assert (text, author, json.loads(tags)) == (
        "Ça va — naïve café 人生",
        "Gabriel García Márquez",
        ["jalapeño", "人生"],
    )


# D7 (edge)
def test_sqlite_path_comes_from_setting(tmp_path):
    # from_crawler only reads crawler.settings, so a stand-in crawler is enough.
    custom = str(tmp_path / "custom.db")
    crawler = SimpleNamespace(settings=Settings({"SQLITE_DB_PATH": custom}))
    assert SQLitePipeline.from_crawler(crawler).db_path == custom

    unset = SimpleNamespace(settings=Settings())
    assert SQLitePipeline.from_crawler(unset).db_path == "quotes.db"


# --- All three pipelines together -------------------------------------------

# E1 (major)
def test_full_pipeline_chain_saves_only_good_cleaned_items(db_path, spider):
    chain = [CleanQuotePipeline(), DedupPipeline(), SQLitePipeline(db_path)]
    incoming = [
        quote("“Good one.”", "Author A", ["x"]),
        quote("“No author.”", None, ["y"]),
        quote("“Good one.”", "Author A", ["x"]),  # duplicate
        quote("“Good two.”", "Author B", []),
    ]
    for p in chain:
        if hasattr(p, "open_spider"):
            p.open_spider(spider)
    dropped = 0
    try:
        for item in incoming:
            try:
                for p in chain:
                    item = p.process_item(item, spider)
            except DropItem:
                dropped += 1
    finally:
        chain[-1].close_spider(spider)

    assert dropped == 2
    assert rows(db_path) == [
        ("Good one.", "Author A", '["x"]'),
        ("Good two.", "Author B", "[]"),
    ]
