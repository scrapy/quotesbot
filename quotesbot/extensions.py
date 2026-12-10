# -*- coding: utf-8 -*-

# Extensions, enabled in EXTENSIONS in settings.py.
# See: https://docs.scrapy.org/en/latest/topics/extensions.html

import logging

from scrapy import signals
from scrapy.exceptions import NotConfigured

logger = logging.getLogger(__name__)


class PaginationCheck:
    """Log an error if a finished crawl scraped fewer items than EXPECTED_MIN_ITEMS.

    The spiders stop quietly when a page has no next link, so a changed pager
    or a page that failed mid-chain would otherwise look like a normal run.
    Only runs that end with reason "finished" are checked, so smoke runs
    (CLOSESPIDER_PAGECOUNT) and manual stops stay quiet. Set
    EXPECTED_MIN_ITEMS to 0 to turn the check off.
    """

    def __init__(self, stats, min_items):
        self.stats = stats
        self.min_items = min_items

    @classmethod
    def from_crawler(cls, crawler):
        min_items = crawler.settings.getint("EXPECTED_MIN_ITEMS", 0)
        if min_items <= 0:
            raise NotConfigured
        ext = cls(crawler.stats, min_items)
        crawler.signals.connect(ext.spider_closed, signal=signals.spider_closed)
        return ext

    def spider_closed(self, spider, reason):
        if reason != "finished":
            return
        scraped = self.stats.get_value("item_scraped_count", 0)
        if scraped < self.min_items:
            logger.error(
                "Short crawl: scraped %d items, expected at least %d. "
                "The next-page link markup may have changed, or a page failed.",
                scraped,
                self.min_items,
            )
            self.stats.set_value("pagination/short_crawl", True)
