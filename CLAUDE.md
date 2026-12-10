# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

QuotesBot is an educational Scrapy project that scrapes quotes (text, author, tags) from http://quotes.toscrape.com. Tests use pytest (in `tests/`, configured by `pytest.ini`). There is no linter config or dependency manifest (no `requirements.txt`/`pyproject.toml`), so pytest is installed only in `.venv`.

## Environment

A local virtualenv at `.venv/` (Python 3.9, Scrapy 2.13) is untracked. Activate it with `source .venv/bin/activate`, or call `.venv/bin/scrapy` directly. Run Scrapy commands from the repo root so `scrapy.cfg` is found (it points settings at `quotesbot.settings`). Every run prints a `NotOpenSSLWarning` from urllib3 because the system Python is built against LibreSSL. It's harmless.

## Commands

```bash
scrapy list                                  # toscrape-css, toscrape-xpath
scrapy crawl toscrape-css                    # run one spider
scrapy crawl toscrape-css -O quotes.json     # save items, overwriting the file (-o appends instead)
scrapy crawl toscrape-css -s CLOSESPIDER_PAGECOUNT=1   # quick smoke run: stop after one page
scrapy parse --spider=toscrape-css http://quotes.toscrape.com/   # run parse on one URL, show items + follow-up requests
scrapy check                                 # run spider contracts (none defined yet)
scrapy shell http://quotes.toscrape.com/     # try out selectors interactively
scrapy crawl toscrape-css -s SQLITE_DB_PATH=/path/other.db   # write to a different database
sqlite3 quotes.db "SELECT author, text FROM quotes LIMIT 5"   # inspect stored quotes
```

The HTTP cache is on (`HTTPCACHE_ENABLED`, pages never expire). After the first crawl, pages come from `.scrapy/httpcache/` (gitignored), and the stats show `httpcache/hit` instead of downloads. So a change to the site won't show up until you delete that folder or pass `-s HTTPCACHE_ENABLED=False`. Any response with a retried error code (`RETRY_HTTP_CODES`: 500, 502, 503, 504, 522, 524, 408, 429) isn't cached, so a temporary failure isn't replayed on retries or later runs.

## Tests

```bash
pytest                                        # offline suite (no network)
pytest tests/test_pipelines.py::test_dedup_drops_repeated_text   # one test
pytest -m live                                # live smoke test: fetches page 1 of the real site per spider
```

- `pytest.ini` puts the repo root on `sys.path` and skips `live` tests by default (`addopts = -m "not live"`).
- Spider tests parse handwritten HTML built by `quote_html()`/`page()` in `tests/test_spiders.py`, and run on both spiders through a parametrized fixture. Spider files are loaded by path with `importlib`, because their names contain hyphens.
- Pipeline tests call the pipelines directly and use a temporary SQLite file. Don't use `scrapy.utils.test.get_crawler`: it needs an installed Twisted reactor. A `SimpleNamespace(settings=Settings(...))` is enough for `from_crawler`.
To check a crawl change end to end, also run both spiders and compare their output. They should produce identical items. The site has 10 pages of 10 quotes each, so a full crawl gives 100 items.

## Architecture

- `quotesbot/spiders/toscrape-css.py` and `toscrape-xpath.py` are intentionally parallel implementations: they extract the **same** data from the same site, one with CSS selectors and one with XPath. A change to the extracted fields or crawl logic in one should usually be mirrored in the other.
- Each spider's `parse` yields plain dicts (`text`, `author`, `tags`) and follows the `li.next` pagination link via `response.urljoin` until no next page remains.
- The XPath spider matches classes with `has-class("x")`, a parsel extension to XPath that behaves like CSS `.x`. Don't use `@class="x"`: it only matches when the class attribute is exactly `x`, so the two spiders would extract different data. The CSS selectors match at any depth (`span.text`), so the XPath ones use `.//` too.
- The spiders use the older selector API, `extract_first()` and `extract()`. It still works, but newer code would use `get()` and `getall()`. If you switch, change both spiders.
- `pipelines.py` has three pipelines, enabled in `ITEM_PIPELINES`, that run in this order for every spider:
  1. `CleanQuotePipeline` drops items whose author or text is missing, empty or only whitespace. It trims the author and strips surrounding whitespace and curly quotes `“ ”` from `text`.
  2. `DedupPipeline` drops repeated quote text within one run.
  3. `SQLitePipeline` upserts each item into the `quotes` table of a SQLite file. Rows are unique on `text`, so re-running a crawl, or running both spiders, still leaves 100 rows. `tags` is stored as a JSON array string.
- `extensions.py` has `PaginationCheck`, enabled in `EXTENSIONS`. The spiders stop quietly when a page has no `li.next`, so when a run ends with reason `finished` it logs an error (and sets the `pagination/short_crawl` stat) if fewer than `EXPECTED_MIN_ITEMS` (100) items were scraped. Smoke runs such as `CLOSESPIDER_PAGECOUNT=1` aren't checked. Use `-s EXPECTED_MIN_ITEMS=0` to turn it off.
- Because of `CleanQuotePipeline`, items in `-O` output files no longer have curly quotes around `text`.
- `items.py` (`QuotesbotItem`) is an unused `scrapy startproject` stub; the spiders yield plain dicts.
- `settings.py` is mostly the default template. Its active non-defaults are `ROBOTSTXT_OBEY = True`, `ITEM_PIPELINES`, `EXTENSIONS` with `EXPECTED_MIN_ITEMS`, the politeness settings (`DOWNLOAD_DELAY = 1`, `CONCURRENT_REQUESTS = 8`, AutoThrottle on), the retry settings (`RETRY_TIMES = 3` and the explicit `RETRY_HTTP_CODES`), the HTTP cache settings, and `SQLITE_DB_PATH` (default `quotes.db`, relative to where `scrapy` runs, and gitignored). Uncached crawls take about 13 s because of the 1 s delay; cached ones take about 1 s.
- Spider filenames contain hyphens, so they can't be imported as normal Python modules. Scrapy discovers them via `SPIDER_MODULES`, and they're referenced by their `name` attribute.
