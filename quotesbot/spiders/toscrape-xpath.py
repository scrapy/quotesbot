# -*- coding: utf-8 -*-
import scrapy


class ToScrapeSpiderXPath(scrapy.Spider):
    name = 'toscrape-xpath'
    start_urls = [
        'http://quotes.toscrape.com/',
    ]

    # has-class("x") is a parsel extension to XPath. It matches any element
    # whose class list contains "x", just like CSS ".x". (Plain @class="x"
    # only matches when the class attribute is exactly "x".)
    def parse(self, response):
        for quote in response.xpath('//div[has-class("quote")]'):
            yield {
                'text': quote.xpath('.//span[has-class("text")]/text()').extract_first(),
                'author': quote.xpath('.//small[has-class("author")]/text()').extract_first(),
                'tags': quote.xpath('.//div[has-class("tags")]/a[has-class("tag")]/text()').extract()
            }

        next_page_url = response.xpath('//li[has-class("next")]/a/@href').extract_first()
        if next_page_url is not None:
            yield scrapy.Request(response.urljoin(next_page_url))
