"""Project settings tests (E2)."""
from scrapy.settings import Settings

from quotesbot import settings as project_settings


def load_settings():
    s = Settings()
    s.setmodule(project_settings, priority="project")
    return s


# E2 (edge)
def test_pipelines_run_in_expected_order():
    pipelines = load_settings().getdict("ITEM_PIPELINES")
    in_order = sorted(pipelines, key=pipelines.get)
    assert in_order == [
        "quotesbot.pipelines.CleanQuotePipeline",
        "quotesbot.pipelines.DedupPipeline",
        "quotesbot.pipelines.SQLitePipeline",
    ]


# E2 (edge)
def test_http_cache_is_on_and_skips_error_responses():
    s = load_settings()
    assert s.getbool("HTTPCACHE_ENABLED") is True
    ignored = s.getlist("HTTPCACHE_IGNORE_HTTP_CODES")
    for code in (429, 500, 502, 503, 504):
        assert code in ignored


# E2 (edge)
def test_pagination_check_is_enabled_with_full_site_minimum():
    s = load_settings()
    assert "quotesbot.extensions.PaginationCheck" in s.getdict("EXTENSIONS")
    assert s.getint("EXPECTED_MIN_ITEMS") == 100


# E2 (edge)
def test_politeness_and_retry_settings_are_explicit():
    s = load_settings()
    assert s.getfloat("DOWNLOAD_DELAY") == 1
    assert s.getint("CONCURRENT_REQUESTS") == 8
    assert s.getbool("AUTOTHROTTLE_ENABLED") is True
    assert s.getbool("RETRY_ENABLED") is True
    assert s.getint("RETRY_TIMES") == 3
    assert set(s.getlist("RETRY_HTTP_CODES")) >= {500, 502, 503, 504, 408, 429}


# E2 (edge): a cached error would be replayed on every retry
def test_every_retried_status_code_is_excluded_from_the_cache():
    s = load_settings()
    assert set(s.getlist("RETRY_HTTP_CODES")) <= set(s.getlist("HTTPCACHE_IGNORE_HTTP_CODES"))
