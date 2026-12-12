import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from retailpulse import api
from retailpulse.pipeline import run


def test_paginated_http_to_snapshot(tmp_path, monkeypatch):
    paths = []
    pages = [
        {
            "tables": {
                "customers": [
                    {
                        "customer_id": 1,
                        "customer_name": "Lee, Jo",
                        "email": "lee@example.com",
                        "created_at": "2024-01-01",
                    }
                ],
                "products": [
                    {
                        "product_id": 2,
                        "product_name": "Cup",
                        "category": "Home",
                        "unit_price": "4.25",
                    }
                ],
            },
            "next_cursor": "a b",
        },
        {
            "tables": {
                "orders": [
                    {
                        "order_id": 3,
                        "customer_id": 1,
                        "order_date": "2024-01-02",
                        "order_status": "completed",
                    }
                ],
                "order_items": [
                    {
                        "order_item_id": 4,
                        "order_id": 3,
                        "product_id": 2,
                        "quantity": 2,
                        "unit_price": 3.75,
                    }
                ],
            }
        },
    ]

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            paths.append(self.path)
            self.send_response(503 if len(paths) == 1 else 200)
            self.end_headers()
            if len(paths) > 1:
                self.wfile.write(json.dumps(pages[len(paths) - 2]).encode())

    monkeypatch.setattr(api.time, "sleep", lambda _: None)
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            result = run(f"http://127.0.0.1:{server.server_port}/feed", tmp_path, None)
        finally:
            server.shutdown()
            thread.join()
    assert paths == ["/feed", "/feed", "/feed?cursor=a+b"]
    assert "3.75" in (result / "order_items.csv").read_text()
    raw = tmp_path / "raw" / result.name / "pages"
    assert json.loads((raw / "00002.json").read_text()) == pages[1]


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://test:key@example.com",
        "https://example.com?key=abc",
        "ftp://localhost",
    ],
)
def test_endpoint_rules(tmp_path, url):
    with pytest.raises(ValueError):
        api.fetch(url, tmp_path)


def test_cursor_cycle(tmp_path, monkeypatch):
    monkeypatch.delenv("RETAILPULSE_API_TOKEN", raising=False)
    monkeypatch.setattr(api, "request_page", lambda *_: b'{"tables": {}, "next_cursor": "a"}')
    with pytest.raises(ValueError, match="repeated"):
        api.fetch("https://example.com", tmp_path)


def test_endpoint_bound_token(tmp_path, monkeypatch):
    monkeypatch.setenv("RETAILPULSE_API_TOKEN", "test-token")
    monkeypatch.setenv("RETAILPULSE_API_ENDPOINT", "https://example.com/feed")
    with pytest.raises(ValueError, match="exact"):
        api.fetch("https://example.com/other", tmp_path)

    def respond(url, token):
        assert token == "test-token"
        return b'{"tables": {}, "tables": {}}'

    monkeypatch.setattr(api, "request_page", respond)
    with pytest.raises(ValueError, match="Repeated"):
        api.fetch("https://example.com/feed", tmp_path)
