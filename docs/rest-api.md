# REST input contract

The client issues a GET to a configured endpoint. The first request omits
the cursor. Subsequent requests use `?cursor=<encoded-value>` on the same endpoint.
Use HTTPS, no URL credentials, query or fragment. Local HTTP is allowed only on
loopback for testing. For an optional bearer token, set RETAILPULSE_API_TOKEN and set
RETAILPULSE_API_ENDPOINT to the exact HTTPS endpoint. A mismatched URL fails
before transmission.
Redirects are disabled.

```bash
python -m retailpulse --api-url "$FEED_URL" --validate-only
python -m retailpulse --api-url "$CHANGES_URL" --delta
```

Set FEED_URL and CHANGES_URL in the shell to your provider's endpoints.
The first command expects a full snapshot. The second accepts a strict delta.
A status-only delivery could consist of this single page.

```json
{
  "tables": {
    "order_status_events": [
      {"event_id": 901, "order_id": 42, "event_date": "2025-08-12", "order_status": "cancelled"}
    ]
  },
  "next_cursor": null
}
```

Each table is an array of objects with exactly the fields in the
[data dictionary](data-dictionary.md). Use strings or numbers for scalar values.
Null becomes a missing field value. Use strings for decimal prices to preserve
the submitted precision. A missing or null next_cursor ends the delivery.
The provider must keep pagination consistent for the duration of one run.

The client saves response bodies under `data/raw/<run-id>/pages/`, converts rows
to CSV and uses the same checks as a file delivery. Each page is limited to
8 MiB and each delivery to 10,000 pages. The client retries connection failures,
HTTP 429 and common server errors twice with one- and two-second delays.
It rejects repeated cursors. Failures before the final page prevent database
writes. A retry restarts from page one.

Run `python -m pytest tests/unit/test_api.py` to exercise a local HTTP feed,
a transient failure, pagination and malformed cursors without external services.
