from collections import deque
from ipaddress import ip_address
import socket
from time import sleep
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup


def _clean_url(url):
    url, _ = urldefrag(url)
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    if parsed.username or parsed.password:
        return None
    if parsed.port not in (None, 80, 443):
        return None
    if not parsed.path:
        url = url.rstrip("/") + "/"
    return url


def _is_public_host(url):
    """Reject localhost and private/reserved IP destinations."""
    parsed = urlparse(url)
    host = (parsed.hostname or "").rstrip(".")
    if not host or host.lower() == "localhost" or host.lower().endswith(".localhost"):
        return False
    try:
        addresses = [ip_address(host)]
    except ValueError:
        try:
            addresses = [
                ip_address(item[4][0])
                for item in socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)
            ]
        except (OSError, ValueError):
            return False
    return bool(addresses) and all(address.is_global for address in addresses)


def _get_safely(session, url):
    """Follow a small number of redirects, validating every destination."""
    current = url
    for _ in range(6):
        if not _is_public_host(current):
            raise ValueError("Blocked a non-public or unsafe network destination.")
        response = session.get(current, timeout=18, allow_redirects=False, stream=False)
        if response.is_redirect or response.is_permanent_redirect:
            location = response.headers.get("Location")
            response.close()
            if not location:
                raise ValueError("The website returned a redirect without a destination.")
            current = _clean_url(urljoin(current, location))
            if not current:
                raise ValueError("The website returned an unsupported redirect URL.")
            continue
        return response
    raise ValueError("Too many redirects.")


def crawl_website(start_url, max_pages=300, delay=0.2, progress_callback=None):
    """Crawl a site and optionally report page-level progress to the UI."""
    start_url = _clean_url(start_url)
    if not start_url:
        raise ValueError("Please provide a valid public http or https website URL.")
    if not _is_public_host(start_url):
        raise ValueError("Only publicly accessible websites can be crawled.")

    start_host = urlparse(start_url).hostname.lower().removeprefix("www.")
    queue = deque([start_url])
    queued = {start_url}
    visited = set()
    rows = []

    session = requests.Session()
    session.trust_env = False
    session.headers.update({
        "User-Agent": "GlobexWebsiteQCCrawler/1.0 (+website quality review)"
    })

    try:
        while queue and len(visited) < max_pages:
            current = queue.popleft()
            if current in visited:
                continue
            visited.add(current)
            page_number = len(visited)

            if progress_callback:
                progress_callback(page_number, max_pages, current, False)

            row = {
                "website": start_url,
                "page_url": current,
                "http_status": None,
                "page_title": "",
                "content_type": "",
                "error": ""
            }
            try:
                response = _get_safely(session, current)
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
                        host = urlparse(target).hostname.lower().removeprefix("www.")
                        if host == start_host and target not in queued and target not in visited:
                            queued.add(target)
                            queue.append(target)
                response.close()
            except (requests.RequestException, ValueError, OSError) as exc:
                row["error"] = str(exc)
            except Exception as exc:
                row["error"] = str(exc)

            rows.append(row)
            if progress_callback:
                progress_callback(page_number, max_pages, current, True)
            if delay:
                sleep(delay)
    finally:
        session.close()

    return rows
