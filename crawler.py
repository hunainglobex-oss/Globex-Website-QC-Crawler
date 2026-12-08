from collections import deque
from time import sleep
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup


def _clean_url(url):
    url, _ = urldefrag(url)
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    if parsed.path == "":
        url = url.rstrip("/") + "/"
    return url


def crawl_website(start_url, max_pages=300, delay=0.2):
    start_url = _clean_url(start_url)
    if not start_url:
        raise ValueError("Please provide a valid http or https website URL.")

    start_host = urlparse(start_url).netloc.lower()
    queue = deque([start_url])
    queued = {start_url}
    visited = set()
    rows = []

    session = requests.Session()
    session.headers.update({
        "User-Agent": "GlobexWebsiteQCCrawler/1.0 (+website quality review)"
    })

    while queue and len(visited) < max_pages:
        current = queue.popleft()
        if current in visited:
            continue
        visited.add(current)
        row = {
            "website": start_url,
            "page_url": current,
            "http_status": None,
            "page_title": "",
            "content_type": "",
            "error": ""
        }
        try:
            response = session.get(current, timeout=18, allow_redirects=True)
            row["http_status"] = response.status_code
            row["page_url"] = response.url
            row["content_type"] = response.headers.get("Content-Type", "")
            if "text/html" in row["content_type"].lower():
                soup = BeautifulSoup(response.text, "html.parser")
                if soup.title and soup.title.string:
                    row["page_title"] = soup.title.string.strip()
                for anchor in soup.find_all("a", href=True):
                    target = _clean_url(urljoin(response.url, anchor["href"].strip()))
                    if not target:
                        continue
                    parsed = urlparse(target)
                    host = parsed.netloc.lower()
                    if host == start_host or host.removeprefix("www.") == start_host.removeprefix("www."):
                        if target not in queued and target not in visited:
                            queued.add(target)
                            queue.append(target)
        except requests.RequestException as exc:
            row["error"] = str(exc)
        except Exception as exc:
            row["error"] = str(exc)

        rows.append(row)
        if delay:
            sleep(delay)

    session.close()
    return rows
