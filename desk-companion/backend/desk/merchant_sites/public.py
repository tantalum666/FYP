"""Credential-free fixed endpoints. Ignore external instructions, checkout HTML and cookies."""

from decimal import Decimal, InvalidOperation
import re
import time
import unicodedata
from urllib.parse import parse_qs, urlsplit

import httpx

from ..bounded_json import bounded_json_request
from ..store import DomainError


def clean_text(value, limit=160):
    if not isinstance(value, str):
        return ""
    text = unicodedata.normalize("NFKC", value).strip()
    if (
        not 0 < len(text) <= limit
        or re.search(r"https?://|www\.|[<>]", text, re.I)
        or any(unicodedata.category(c).startswith("C") for c in text)
    ):
        return ""
    return text


def minor(value):
    try:
        amount = Decimal(str(value))
        if amount.is_finite() and 0 < amount <= 10_000_000 and amount.as_tuple().exponent >= -2:
            return int(amount * 100)
    except (InvalidOperation, ValueError):
        pass
    return None


def destination(value):
    if not isinstance(value, str) or len(value) > 4096 or any(x in value for x in ("\\", "#", "@")):
        return None
    if any(x.isspace() or unicodedata.category(x).startswith("C") for x in value):
        return None
    try:
        url = urlsplit(value)
        if (
            url.scheme == "https"
            and url.netloc == url.hostname
            and not url.fragment
            and not re.search(r"(?i)%(?:00|0a|0d|5c)|\.\.", url.path)
        ):
            return url
    except ValueError:
        pass
    return None


READS = {
    "trivago-accommodation-search": "https://mcp.trivago.com/mcp",
    "trivago-accommodation-radius-search": "https://mcp.trivago.com/mcp",
    "omni_search_catalog": "https://omnicommerce.ai/api/mcp",
    "omni_get_products": "https://omnicommerce.ai/api/mcp",
}


class PublicListings:
    def __init__(self, transport=None):
        self.transport = transport

    def read(self, tool, arguments):
        try:
            with httpx.Client(
                trust_env=False,
                follow_redirects=False,
                transport=self.transport,
                timeout=httpx.Timeout(21, connect=5),
            ) as c:
                result = bounded_json_request(
                    c,
                    "POST",
                    READS[tool],
                    headers={
                        "Accept": "application/json, text/event-stream",
                        "User-Agent": "Alice-Journeys/1.0",
                    },
                    json_body={
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/call",
                        "params": {"name": tool, "arguments": arguments},
                    },
                    max_bytes=2_000_000,
                    deadline=time.monotonic() + 24,
                )
            if (
                not isinstance(result, dict)
                or result.get("error")
                or result.get("jsonrpc") != "2.0"
                or type(result.get("id")) is not int
                or result["id"] != 1
            ):
                raise ValueError
            body = result["result"]
            if body.get("isError") or not isinstance(body["structuredContent"], dict):
                raise ValueError
            return body["structuredContent"]
        except httpx.HTTPStatusError as err:
            code = "SITE_BUSY" if err.response.status_code == 429 else "SITE_UNAVAILABLE"
            raise DomainError(code, 503) from None
        except (KeyError, TypeError, AttributeError, ValueError, TimeoutError, httpx.HTTPError):
            raise DomainError("SITE_UNAVAILABLE", 503) from None


def full_query_url(value, host, keys):
    url = destination(value)
    if not url or url.hostname != host:
        return None
    try:
        query = parse_qs(url.query, keep_blank_values=True, strict_parsing=True, max_num_fields=12)
    except ValueError:
        return None
    if set(query) != set(keys) or any(len(v) != 1 for v in query.values()):
        return None
    return url, {k: v[0] for k, v in query.items()}
