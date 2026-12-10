"""PaginationCheck extension tests. Called directly, no reactor needed."""
import logging
from types import SimpleNamespace

import pytest
from scrapy.exceptions import NotConfigured
from scrapy.settings import Settings
from scrapy.statscollectors import MemoryStatsCollector

from quotesbot.extensions import PaginationCheck


def make(items, min_items=100):
    stats = MemoryStatsCollector.__new__(MemoryStatsCollector)
    stats._stats = {} if items is None else {"item_scraped_count": items}
    return PaginationCheck(stats, min_items), stats


def test_full_crawl_logs_nothing(caplog):
    ext, stats = make(100)
    with caplog.at_level(logging.ERROR):
        ext.spider_closed(None, "finished")
    assert not caplog.records
    assert stats.get_value("pagination/short_crawl") is None


def test_short_finished_crawl_logs_error_and_sets_stat(caplog):
    ext, stats = make(10)
    with caplog.at_level(logging.ERROR):
        ext.spider_closed(None, "finished")
    assert "scraped 10 items, expected at least 100" in caplog.text
    assert stats.get_value("pagination/short_crawl") is True


def test_zero_items_counts_as_short(caplog):
    ext, _ = make(None)
    with caplog.at_level(logging.ERROR):
        ext.spider_closed(None, "finished")
    assert "scraped 0 items" in caplog.text


def test_early_stop_is_not_checked(caplog):
    ext, _ = make(10)
    with caplog.at_level(logging.ERROR):
        ext.spider_closed(None, "closespider_pagecount")
    assert not caplog.records


def test_min_zero_disables_extension():
    crawler = SimpleNamespace(settings=Settings({"EXPECTED_MIN_ITEMS": 0}))
    with pytest.raises(NotConfigured):
        PaginationCheck.from_crawler(crawler)
