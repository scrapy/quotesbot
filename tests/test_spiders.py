"""Spider parsing tests, run offline against handwritten HTML.

Every test runs on both spiders (CSS and XPath), since they're meant to
extract identical data.
"""
import importlib.util
from pathlib import Path

import pytest
import scrapy
from scrapy.exceptions import DropItem
from scrapy.http import HtmlResponse

from quotesbot.pipelines import CleanQuotePipeline

SPIDER_DIR = Path(__file__).resolve().parent.parent / "quotesbot" / "spiders"
SPIDER_FILES = {"toscrape-css": "toscrape-css.py", "toscrape-xpath": "toscrape-xpath.py"}


def load_spider(name):
    # Spider filenames contain hyphens, so they can't be imported normally.
    path = SPIDER_DIR / SPIDER_FILES[name]
    spec = importlib.util.spec_from_file_location(path.stem.replace("-", "_"), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for obj in vars(module).values():
        if isinstance(obj, type) and issubclass(obj, scrapy.Spider) and obj.name == name:
            return obj()
    raise LookupError(name)


def quote_html(text, author="Albert Einstein", tags=("life", "truth")):
    """One quote block, shaped like the real site's markup."""
    author_html = (
        f'<span>by <small class="author" itemprop="author">{author}</small>'
        f' <a href="/author/x">(about)</a></span>'
        if author is not None
        else ""
    )
    tag_links = "".join(f'<a class="tag" href="/tag/{t}/page/1/">{t}</a>' for t in tags)
    return (
        '<div class="quote" itemscope itemtype="http://schema.org/CreativeWork">'
        f'<span class="text" itemprop="text">{text}</span>'
        f"{author_html}"
        f'<div class="tags">Tags: <meta class="keywords" content="{",".join(tags)}">{tag_links}</div>'
        "</div>"
    )


def page(*quotes, next_href=None, url="http://quotes.toscrape.com/"):
    pager = (
        f'<nav><ul class="pager"><li class="next"><a href="{next_href}">Next</a></li></ul></nav>'
        if next_href
        else ""
    )
    body = f'<html><body><div class="col-md-8">{"".join(quotes)}{pager}</div></body></html>'
    return HtmlResponse(url=url, body=body.encode("utf-8"), encoding="utf-8")


def run_parse(spider, response):
    results = list(spider.parse(response))
    items = [r for r in results if isinstance(r, dict)]
    requests = [r for r in results if isinstance(r, scrapy.Request)]
    return items, requests


@pytest.fixture(params=sorted(SPIDER_FILES))
def spider(request):
    return load_spider(request.param)


# A1 (major)
def test_normal_page_yields_one_item_per_quote(spider):
    response = page(
        quote_html("“First quote.”", "Albert Einstein", ("change", "world")),
        quote_html("“Second quote.”", "Jane Austen", ("books",)),
        next_href="/page/2/",
    )
    items, _ = run_parse(spider, response)
    assert items == [
        {"text": "“First quote.”", "author": "Albert Einstein", "tags": ["change", "world"]},
        {"text": "“Second quote.”", "author": "Jane Austen", "tags": ["books"]},
    ]


# A4 (edge)
def test_quote_without_tags_gives_empty_list(spider):
    items, _ = run_parse(spider, page(quote_html("“No tags here.”", tags=())))
    assert items[0]["tags"] == []


# A5 (edge)
def test_quote_without_author_gives_none_and_is_dropped(spider):
    items, _ = run_parse(spider, page(quote_html("“Anonymous.”", author=None)))
    assert items[0]["author"] is None
    with pytest.raises(DropItem):
        CleanQuotePipeline().process_item(items[0], spider)


# A6 (edge)
def test_page_without_quotes_yields_nothing(spider):
    items, requests = run_parse(spider, page())
    assert items == []
    assert requests == []


# A7 (edge)
def test_special_characters_survive(spider):
    response = page(
        quote_html(
            "“Ça va — naïve café, he said ‘it’s fine’ &amp; left.”",
            "Gabriel García Márquez",
            ("jalapeño", "人生"),
        )
    )
    items, _ = run_parse(spider, response)
    assert items == [
        {
            "text": "“Ça va — naïve café, he said ‘it’s fine’ & left.”",
            "author": "Gabriel García Márquez",
            "tags": ["jalapeño", "人生"],
        }
    ]


# A9 (edge)
def test_css_and_xpath_agree_on_markup_variations():
    variant = (
        '<div class="quote">'
        '<div class="body"><span class="text">“Nested text.”</span></div>'
        '<span>by <small class="author">Jane Austen</small></span>'
        '<div class="tags">'
        '<a class="tag" href="/tag/a/">plain</a>'
        '<a class="tag featured" href="/tag/b/">featured</a>'
        "</div></div>"
    )
    response = page(variant)
    css_items, _ = run_parse(load_spider("toscrape-css"), response)
    xpath_items, _ = run_parse(load_spider("toscrape-xpath"), response)
    expected = [{"text": "“Nested text.”", "author": "Jane Austen", "tags": ["plain", "featured"]}]
    assert css_items == expected
    assert xpath_items == expected
