# -*- coding: utf-8 -*-
import scrapy

from quotesbot.items import QuotesbotItem


class ToScrapeCSSSpider(scrapy.Spider):
    name = "toscrape-css"
    allowed_domains = ["quotes.toscrape.com"]
    start_urls = [
        "https://quotes.toscrape.com/",
    ]

    def parse(self, response):
        for quote in response.css("div.quote"):
            yield QuotesbotItem(
                text=quote.css("span.text::text").get(),
                author=quote.css("small.author::text").get(),
                tags=quote.css("div.tags > a.tag::text").getall(),
            )

        next_page_url = response.css("li.next > a::attr(href)").get()
        if next_page_url:
            yield response.follow(next_page_url, callback=self.parse)
