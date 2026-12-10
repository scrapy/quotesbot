# -*- coding: utf-8 -*-

# Item pipelines. They run in the order set by ITEM_PIPELINES in settings.py.
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html

import json
import sqlite3

from scrapy.exceptions import DropItem


class CleanQuotePipeline:
    """Drop quotes with no text or author, and strip the curly quotes (and any space inside them) around the text.

    Missing (None), empty and whitespace-only values all count as "no value".
    """

    def process_item(self, item, spider):
        author = (item.get("author") or "").strip()
        if not author:
            raise DropItem(f"Missing author: {item!r}")
        text = (item.get("text") or "").strip().strip("“”").strip()
        if not text:
            raise DropItem(f"Missing text: {item!r}")
        item["author"] = author
        item["text"] = text
        return item


class DedupPipeline:
    """Drop any quote whose text was already seen in this run."""

    def open_spider(self, spider):
        self.seen = set()

    def process_item(self, item, spider):
        if item["text"] in self.seen:
            raise DropItem(f"Duplicate quote: {item['text'][:40]}")
        self.seen.add(item["text"])
        return item


class SQLitePipeline:
    """Save each quote to a SQLite database (path set by SQLITE_DB_PATH).

    The quote text is unique, so re-running a crawl updates existing rows
    instead of adding duplicates. Tags are stored as a JSON array string.
    """

    def __init__(self, db_path):
        self.db_path = db_path

    @classmethod
    def from_crawler(cls, crawler):
        return cls(db_path=crawler.settings.get("SQLITE_DB_PATH", "quotes.db"))

    def open_spider(self, spider):
        self.conn = sqlite3.connect(self.db_path)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS quotes (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                text       TEXT NOT NULL UNIQUE,
                author     TEXT NOT NULL,
                tags       TEXT NOT NULL,
                scraped_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        self.conn.commit()

    def close_spider(self, spider):
        self.conn.close()

    def process_item(self, item, spider):
        self.conn.execute(
            """
            INSERT INTO quotes (text, author, tags) VALUES (?, ?, ?)
            ON CONFLICT(text) DO UPDATE SET
                author     = excluded.author,
                tags       = excluded.tags,
                scraped_at = CURRENT_TIMESTAMP
            """,
            (item["text"], item["author"], json.dumps(item.get("tags", []))),
        )
        self.conn.commit()
        return item
