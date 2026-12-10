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
