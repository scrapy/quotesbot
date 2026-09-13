# QuotesBot
This is a Scrapy project to scrape quotes from famous people from [Quotes to Scrape](https://quotes.toscrape.com/).

This project is only meant for educational purposes.


## Extracted data

This project extracts quotes, combined with the respective author names and tags.
The extracted data looks like this sample (with UTF-8 characters preserved):

    {
        'author': 'Douglas Adams',
        'text': '“I may not have gone where I intended to go, but I think I ...”',
        'tags': ['life', 'navigation']
    }


## Spiders

This project contains two spiders and you can list them using the `list`
command:

    $ scrapy list
    toscrape-css
    toscrape-xpath

Both spiders extract the same data from the same website, but `toscrape-css`
employs CSS selectors, while `toscrape-xpath` employs XPath expressions.

You can learn more about the spiders by going through the
[Scrapy Tutorial](https://docs.scrapy.org/en/latest/intro/tutorial.html).


## Running the spiders

Create a virtual environment and install the pinned major-version dependency:

    $ python -m venv .venv
    $ .venv\Scripts\activate  # Windows PowerShell
    $ python -m pip install -r requirements.txt

You can run a spider using the `scrapy crawl` command, such as:

    $ scrapy crawl toscrape-css

If you want to save the scraped data to a file, you can pass the `-o` option:
    
    $ scrapy crawl toscrape-css -O quotes.json
