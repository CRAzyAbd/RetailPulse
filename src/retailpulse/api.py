"""Fetch a cursor-paginated JSON feed and project it onto the CSV contract."""

import csv
import json
import os
import time
from contextlib import ExitStack
from decimal import Decimal
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .contract import DELTA_COLUMNS

MAX_BYTES = 8 * 1024 * 1024
MAX_PAGES = 10_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward authorization or cursors to another endpoint.


def request_page(url: str, token: str | None) -> bytes:
    request = Request(url, headers={"Accept": "application/json"})
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    client = build_opener(NoRedirect)
    for attempt in range(3):
        try:
            with client.open(request, timeout=20) as response:
                if response.status != 200:
                    raise ValueError("Expected one complete HTTP 200 page")
                payload = response.read(MAX_BYTES + 1)
                if len(payload) > MAX_BYTES:
                    raise ValueError("API page exceeded 8 MiB")
                return payload
        except HTTPError as exc:
            exc.close()
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise RuntimeError(f"API returned HTTP {exc.code}") from None
        except (URLError, HTTPException, TimeoutError, ConnectionError):
            if attempt == 2:
                raise RuntimeError("API unavailable after three attempts") from None
        time.sleep(2**attempt)
    raise RuntimeError("API retry limit reached")


def unique_fields(pairs: list[tuple]) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Repeated JSON field")
    return obj


def fetch(endpoint: str, folder: Path) -> None:
    parts = urlsplit(endpoint)
    local = parts.hostname in {"localhost", "127.0.0.1", "::1"}
    if not parts.hostname or parts.username is not None or parts.query or parts.fragment:
        raise ValueError("Supply an API URL without credentials, query or fragment")
    if parts.scheme != "https" and not (local and parts.scheme == "http"):
        raise ValueError("API requires HTTPS outside loopback")
    token = os.getenv("RETAILPULSE_API_TOKEN") if parts.scheme == "https" else None
    if token and os.getenv("RETAILPULSE_API_ENDPOINT") != endpoint:
        raise ValueError("Authenticated requests require an exact RETAILPULSE_API_ENDPOINT match")
    pages = folder / "pages"
    pages.mkdir(parents=True)
    cursor = None
    seen = set()
    writers = {}
    with ExitStack() as files:
        for number in range(1, MAX_PAGES + 1):
            query = "?" + urlencode({"cursor": cursor}) if cursor else ""
            payload = request_page(endpoint + query, token)
            (pages / f"{number:05d}.json").write_bytes(payload)
            page = json.loads(payload, parse_float=Decimal, object_pairs_hook=unique_fields)
            if not isinstance(page, dict) or not isinstance(page.get("tables"), dict):
                raise ValueError(f"Expected tables object on page {number}")
            for name, rows in page["tables"].items():
                if name not in DELTA_COLUMNS or not isinstance(rows, list):
                    raise ValueError(f"Unexpected table or format on page {number}")
                fields = DELTA_COLUMNS[name]
                for row in rows:
                    if not isinstance(row, dict) or set(row) != set(fields):
                        raise ValueError(f"Invalid {name} fields on page {number}")
                    if any(type(v) not in (str, int, Decimal, type(None)) for v in row.values()):
                        raise ValueError(f"Invalid {name} value on page {number}")
                    if name not in writers:
                        stream = files.enter_context(
                            (folder / f"{name}.csv").open("x", newline="", encoding="utf-8")
                        )
                        writers[name] = csv.DictWriter(stream, fieldnames=fields)
                        writers[name].writeheader()
                    writers[name].writerow(row)
            cursor = page.get("next_cursor")
            if cursor is None:
                return
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise ValueError("Invalid or repeated API cursor")
            seen.add(cursor)
    raise ValueError("API page limit reached")
