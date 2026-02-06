from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import requests
import time
import html

app = FastAPI()
templates = Jinja2Templates(directory="templates")

# Reddit requires a proper User-Agent
HEADERS = {
    "User-Agent": "my-reddit-clone-bot/0.1 by yourusername"
}

# Simple in-memory cache
cache = {}
CACHE_TIME = 300  # seconds


def fetch_json(url):
    """Fetch JSON from Reddit with caching."""
    now = time.time()
    if url in cache:
        data, timestamp = cache[url]
        if now - timestamp < CACHE_TIME:
            return data

    try:
        r = requests.get(url, headers=HEADERS, timeout=10)
        r.raise_for_status()
        data = r.json()
        cache[url] = (data, now)
        return data
    except requests.HTTPError as e:
        raise HTTPException(status_code=r.status_code, detail=f"Error fetching {url}")
    except requests.RequestException as e:
        raise HTTPException(status_code=500, detail="Error connecting to Reddit")
    except ValueError:
        raise HTTPException(status_code=500, detail="Invalid JSON response from Reddit")


# ---------------- HOME ----------------
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ---------------- SUBREDDIT ----------------
@app.get("/r/{subreddit}", response_class=HTMLResponse)
def subreddit_view(request: Request, subreddit: str, after: str = None):
    url = f"https://www.reddit.com/r/{subreddit}.json"
    if after:
        url += f"?after={after}"

    data = fetch_json(url)

    # Check if subreddit exists
    if "data" not in data or "children" not in data["data"]:
        raise HTTPException(status_code=404, detail="Subreddit not found")

    posts = []
    after_token = data["data"].get("after")

    for post in data["data"]["children"]:
        p = post["data"]

        image_url = None
        if p.get("post_hint") == "image":
            image_url = p.get("url")
        elif "preview" in p and p["preview"]["images"]:
            image_url = p["preview"]["images"][0]["source"]["url"]

        if image_url:
            image_url = html.unescape(image_url)

        posts.append({
            "id": p["id"],
            "title": p["title"],
            "author": p["author"],
            "score": p["score"],
            "comments": p["num_comments"],
            "image": image_url
        })

    return templates.TemplateResponse(
        "subreddit.html",
        {
            "request": request,
            "subreddit": subreddit,
            "posts": posts,
            "after": after_token
        }
    )
