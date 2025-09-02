from fastapi import FastAPI
import feedparser

DEFAULT_LIMIT = 20

app = FastAPI(title="RSS Aggregator")

# Default sources list - every sources has {url, name}
SOURCES = [
    {"url": "https://medium.redturtle.it/feed", "name": "Red Turtle"},
    {"url": "fakesite.simo", "name": "not exist"},# this source does not exist
    {"url": "https://feeds.bbci.co.uk/news/rss.xml", "name": "BBC News"},

]

"""
    Using feedparser https://feedparser.readthedocs.io/en/latest/
    read from a single source.
    return dict list with title, link, published_at and source
"""
def parse_feed(source: dict, per_source_limit: int = DEFAULT_LIMIT):

    url = source["url"]
    feed = feedparser.parse(url)
    feed_title = source.get("name") or feed.feed.get("title", url)

    items = []

    entries = feed.entries[:per_source_limit] if per_source_limit else feed.entries

    for entry in entries:
        title = entry.get("title")
        link = entry.get("link")
        published_at = entry.get("published") or entry.get("updated")
        parsed_dt = entry.get("published_parsed") or entry.get("updated_parsed")

        if title and link:
            items.append({
                "title": title,
                "link": link,
                "published_at": published_at,
                "source": feed_title,
                "_parsed": parsed_dt,  # for internal sorting
            })

    return items

""" List all sources """
@app.get("/sources")
def list_sources():
    return {"sources": SOURCES}

""" ADD or UPDATE (by url) one source """
@app.post("/sources")
def add_source(url: str, name: str = None):

    for s in SOURCES:

        if s["url"] == url: # already exist same url
            if name is not None:
                s["name"] = name
            return {"sources": SOURCES}

    SOURCES.append({"url": url, "name": name})
    return {"sources": SOURCES}

""" Remove source by url """
@app.delete("/sources")
def remove_source(url: str):
    global SOURCES
    SOURCES = [s for s in SOURCES if s["url"] != url]
    return {"sources": SOURCES}

""" All sources feed ordered by date with simple pagination """
@app.get("/items")
def get_items(limit: int = DEFAULT_LIMIT, page: int = 0,):

    # avoid negative limit or page
    if limit < 1: limit = 1

    if page < 1: page = 1

    all_items = []
    errors = []

    for src  in SOURCES:
        try:
            all_items.extend(parse_feed(src , per_source_limit=limit))
        except Exception as e:
            errors.append({"url": src .get("url"), "error": str(e)})

    # order by parsed date - none go to the end
    all_items.sort(key=lambda x: (x.get("_parsed") is None, x.get("_parsed")), reverse=True)

    # pagination
    start = (page - 1) * limit # starts from item..
    end = start + limit # ends from item..
    page_items = all_items[start:end] # array slice from start to end

    total = len(all_items)

    # remove internal ordering
    for it in page_items:
        it.pop("_parsed", None)

    total_pages = (total + limit - 1) // limit if total else 1 # if total 0 then page 1 else rounded up integer division
    next_page = page + 1 if page < total_pages else None # next page is less than total

    return {
        "items": page_items,
        "paging": {
            "limit": limit,
            "page": page,
            "total_items": total,
            "total_pages": total_pages,
            "next_page": next_page
        },
        "errors": errors
    }

""" Single source feed ( by name or url ) """
@app.get("/items/source")
def get_items_from_source(name: str = None, url: str = None, per_source_limit: int = DEFAULT_LIMIT):
    
    if not name and not url:
        return {"error": "Devi fornire almeno 'name' o 'url' della sorgente"}

    # find source
    source = None
    for s in SOURCES:
        if url and s.get("url") == url:
            source = s
            break
        if name and s.get("name") and s.get("name").lower() == name.lower():
            source = s
            break

    if not source:
        return {"error": "Sorgente non trovata"}

    try:
        items = parse_feed(source, per_source_limit=per_source_limit)
    except Exception as e:
        return {"error": f"Errore con {source.get('url')}: {e}"}

    # order by date
    items.sort(key=lambda x: (x.get("_parsed") is None, x.get("_parsed")), reverse=True)

     # remove internal ordering
    for it in items:
        it.pop("_parsed", None)

    return {"source": source, "items": items}

    
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
