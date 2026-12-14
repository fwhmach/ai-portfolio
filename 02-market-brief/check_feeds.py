import feedparser

FEEDS = {
    "RBA": "https://www.rba.gov.au/rss/rss-cb-media-releases.xml",
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
    "Guardian AU Business": "https://www.theguardian.com/au/business/rss",
    "ABC Business": "https://www.abc.net.au/news/feed/51892/rss.xml",
}

for name, url in FEEDS.items():
    feed = feedparser.parse(url)
    if feed.entries:
        print(f"OK    {name}: {len(feed.entries)} entries | latest: {feed.entries[0].title}")
    else:
        print(f"FAIL  {name}: {feed.get('bozo_exception', 'no entries')}")