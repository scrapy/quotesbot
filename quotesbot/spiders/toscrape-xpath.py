# -*- coding: utf-8 -*-
import scrapy

from quotesbot.items import QuotesbotItem


class ToScrapeSpiderXPath(scrapy.Spider):
    name = 'toscrape-xpath'
    allowed_domains = ['quotes.toscrape.com']
    start_urls = [
        'https://quotes.toscrape.com/',
    ]

    def parse(self, response):
        for quote in response.xpath(
            '//div[contains(concat(" ", normalize-space(@class), " "), " quote ")]'
        ):
            yield QuotesbotItem(
                text=quote.xpath('./span[contains(@class, "text")]/text()').get(),
                author=quote.xpath('.//small[contains(@class, "author")]/text()').get(),
                tags=quote.xpath(
                    './/div[contains(@class, "tags")]/a[contains(@class, "tag")]/text()'
                ).getall(),
            )

        next_page_url = response.xpath('//li[contains(@class, "next")]/a/@href').get()
        if next_page_url:
            yield response.follow(next_page_url, callback=self.parse)
