"""Shopify dev store only. One unpaid draft, then read the hosted test payment."""

from decimal import Decimal, InvalidOperation
import json
import os
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit

from cryptography.fernet import InvalidToken
import httpx

from .bounded_json import bounded_json_request
from .shopify_catalog_provider import money_unit
from .store import DomainError
from .vault import Vault

VERSION = "2026-10"
DOMAIN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.myshopify\.com")
SHOP_ID = re.compile(r"gid://shopify/Shop/[1-9][0-9]*")
DRAFT_ID = re.compile(r"gid://shopify/DraftOrder/[1-9][0-9]*")
ORDER_ID = re.compile(r"gid://shopify/Order/[1-9][0-9]*")
SCOPES = {"write_draft_orders", "read_orders"}
STORE = "query TestStore { shop { id myshopifyDomain plan { partnerDevelopment } } }"
CREATE = """mutation StartTest($input: DraftOrderInput!) {
  draftOrderCreate(input: $input) { userErrors { field message } draftOrder { id } }
}"""
FIELDS = """
  id tags status invoiceUrl totalPriceSet { presentmentMoney { amount currencyCode } }
  lineItems(first: 2) { nodes { sku quantity requiresShipping taxable custom } }
  order {
    id name test displayFinancialStatus cancelledAt
    currentTotalPriceSet { presentmentMoney { amount currencyCode } }
    lineItems(first: 2) { nodes { sku quantity } }
    transactionsCount { count precision }
    transactions {
      id test gateway kind status amountSet { presentmentMoney { amount currencyCode } }
    }
  }
"""
READ = "query TestDraft($id: ID!) { draftOrder(id: $id) {" + FIELDS + "} }"
FIND = """query RecoverTestDraft($filter: String!) {
  draftOrders(first: 2, query: $filter) { nodes { """ + FIELDS + " } } }"


def configuration_error():
    return DomainError("SHOPIFY_DEV_CONFIG", 409)


def unverified():
    return DomainError("SHOPIFY_TEST_UNVERIFIED", 502)


def profile(directory):
    if not directory:
        return None
    path = Path(directory)
    try:
        if not path.is_absolute() or path.resolve() != path or not path.is_dir():
            return None
        for entry in (path, path / "vault.key", path / "shopify-dev.sealed"):
            info = entry.stat()
            if entry.is_symlink() or info.st_uid != os.getuid() or info.st_mode & 0o077:
                return None
            if entry != path and (not entry.is_file() or info.st_size > 8192):
                return None
        raw = json.loads(Vault(path).decrypt((path / "shopify-dev.sealed").read_text()))
        if (isinstance(raw, dict) and raw.get("gateway") == "bogus"
                and SHOP_ID.fullmatch(raw["shop_id"]) and DOMAIN.fullmatch(raw["domain"])
                and all(isinstance(raw[k], str) and raw[k].strip() for k in ("client_id", "client_secret"))):
            return raw
    except (InvalidToken, OSError, KeyError, ValueError, TypeError):
        pass
    return None


def matches(money, row):
    try:
        shown = money["presentmentMoney"]
        # MoneyV2.amount is a GraphQL Decimal string. Decimal() on its own
        # would accept booleans and strings containing digit separators.
        if not isinstance(shown["amount"], str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", shown["amount"]):
            return False
        price = Decimal(shown["amount"])
        return (shown["currencyCode"] == row["currency"] and price.is_finite()
                and price == money_unit(row["currency"]) * row["approved"])
    except (InvalidOperation, KeyError, ValueError, TypeError):
        return False


def _checkout_link(domain, url):
    if not isinstance(url, str) or len(url) > 2048 or any(c.isspace() or c == "\\" for c in url):
        raise unverified()
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.netloc != domain
            or "/invoices/" not in parsed.path or not parsed.path.rsplit("/", 1)[-1]):
        raise unverified()
    return url


def verify(draft, row, domain):
    """Do not confuse an invoice link, authorized card or completed draft with a test capture."""
    try:
        if (type(row["quantity"]) is not int or not 1 <= row["quantity"] <= 20
                or type(row["approved"]) is not int or type(row["unit_minor"]) is not int
                or row["unit_minor"] <= 0 or row["approved"] != row["unit_minor"] * row["quantity"]
                or not DRAFT_ID.fullmatch(draft["id"]) or row.get("draft_id", draft["id"]) != draft["id"]
                or not isinstance(draft["tags"], list) or not all(isinstance(tag, str) for tag in draft["tags"])
                or row["tag"] not in draft["tags"] or not matches(draft["totalPriceSet"], row)):
            raise unverified()
        line, = draft["lineItems"]["nodes"]
        if (line["sku"] != row["tag"] or type(line["quantity"]) is not int or line["quantity"] != row["quantity"]
                or line["requiresShipping"] is not False or line["taxable"] is not False
                or line["custom"] is not True):
            raise unverified()
        order = draft["order"]
        if order is None and not row.get("receipt") and draft["status"] in {"OPEN", "INVOICE_SENT"}:
            return {"state": "awaiting_test_payment", "url": _checkout_link(domain, draft["invoiceUrl"])}
        if (draft["status"] != "COMPLETED" or not ORDER_ID.fullmatch(order["id"])
                or order["test"] is not True or order["cancelledAt"] is not None
                or order["displayFinancialStatus"] != "PAID" or not matches(order["currentTotalPriceSet"], row)):
            raise unverified()
        item, = order["lineItems"]["nodes"]
        if item["sku"] != row["tag"] or type(item["quantity"]) is not int or item["quantity"] != row["quantity"]:
            raise unverified()
        # A truncated list can hide a second capture, or the only successful
        # attempt after several declines. Recheck the original order if the
        # count and the transaction list have not converged yet.
        transactions = order["transactions"]
        count = order["transactionsCount"]
        if (not isinstance(transactions, list) or count["precision"] != "EXACT"
                or type(count["count"]) is not int or count["count"] != len(transactions)):
            raise unverified()
        seen = set()
        for tx in transactions:
            # A successful sale is not conclusive if another attempt is
            # unsettled, duplicated, or funds have since been returned.
            if (tx["test"] is not True or tx["status"] not in {"SUCCESS", "FAILURE"}
                    or not re.fullmatch(r"gid://shopify/OrderTransaction/[1-9][0-9]*", tx["id"])
                    or tx["id"] in seen
                    or (tx["status"] == "SUCCESS" and tx["kind"] not in {"SALE", "CAPTURE", "AUTHORIZATION"})):
                raise unverified()
            seen.add(tx["id"])
        paid, = [tx for tx in transactions if tx["status"] == "SUCCESS"
                 and tx["kind"] in {"SALE", "CAPTURE"}]
        if (paid["gateway"] not in {"bogus", "test_payment_gateway"}
                or not matches(paid["amountSet"], row)
                or not re.fullmatch(r"[-\w#]{1,64}", order["name"])):
            raise unverified()
        receipt = {"order_id": order["id"], "order": order["name"], "payment_id": paid["id"],
                   "charged_minor": row["approved"], "currency": row["currency"]}
        if row.get("receipt") and row["receipt"] != receipt:
            raise unverified()
        return {"state": "completed", "receipt": receipt}
    except (ValueError, TypeError, KeyError, AttributeError):
        raise unverified() from None


class DevStore:
    def __init__(self, account, transport=None):
        self.account = account
        self.transport = transport
        self.lock = threading.Lock()
        self._token = None
        self._expires = 0

    def _access(self, client, root):
        with self.lock:
            if self._token and self._expires > time.monotonic():
                return self._token
            data = bounded_json_request(
                client, "POST", root + "/admin/oauth/access_token", headers={},
                form_body={"grant_type": "client_credentials", "client_id": self.account["client_id"],
                           "client_secret": self.account["client_secret"]}, max_bytes=16384,
            )
            scopes = set(data["scope"].split(","))
            if (not SCOPES <= scopes or not scopes <= SCOPES | {"read_draft_orders"}
                    or not isinstance(data["access_token"], str) or not data["access_token"]
                    or type(data["expires_in"]) is not int or data["expires_in"] <= 60):
                raise configuration_error()
            self._token = data["access_token"]
            self._expires = time.monotonic() + min(86400, data["expires_in"]) - 60
            return self._token

    def _call(self, query, variables=None):
        if not self.account or not DOMAIN.fullmatch(self.account["domain"]):
            raise configuration_error()
        root = "https://" + self.account["domain"]
        try:
            with httpx.Client(transport=self.transport, trust_env=False, follow_redirects=False,
                              timeout=httpx.Timeout(9, connect=4)) as client:
                result = bounded_json_request(
                    client, "POST", root + "/admin/api/" + VERSION + "/graphql.json",
                    headers={"X-Shopify-Access-Token": self._access(client, root)},
                    json_body={"query": query, "variables": variables or {}},
                )
            if result.get("errors") or not isinstance(result.get("data"), dict):
                raise unverified()
            return result["data"]
        except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError, TimeoutError):
            raise unverified() from None

    def check(self):
        shop = self._call(STORE).get("shop") or {}
        if (not isinstance(shop, dict) or not SHOP_ID.fullmatch(str(shop.get("id", "")))
                or shop.get("myshopifyDomain") != self.account["domain"]
                or not isinstance(shop.get("plan"), dict) or shop["plan"].get("partnerDevelopment") is not True
                or self.account.get("shop_id", shop["id"]) != shop["id"]):
            raise configuration_error()
        return shop["id"]

    def create(self, row, guard):
        # No email, address, merchant URL or product description goes to this store.
        # A custom non-shipping test line represents only the buyer-reviewed subtotal.
        line = {"title": "Alice Journeys · Checkout test", "sku": row["tag"], "quantity": row["quantity"],
                "taxable": False, "requiresShipping": False,
                "originalUnitPriceWithCurrency": {"currencyCode": row["currency"],
                    "amount": str(money_unit(row["currency"]) * row["unit_minor"])}}
        guard()
        result = self._call(CREATE, {"input": {"lineItems": [line], "tags": [row["tag"]],
                                              "presentmentCurrencyCode": row["currency"]}})
        body = result.get("draftOrderCreate")
        if not isinstance(body, dict) or body.get("userErrors") != []:
            raise unverified()
        ident = (body.get("draftOrder") or {}).get("id")
        if not isinstance(ident, str) or not DRAFT_ID.fullmatch(ident):
            raise unverified()
        return ident

    def read(self, row):
        if not self.account or row["shop_id"] != self.account["shop_id"]:
            raise configuration_error()
        try:
            if row.get("draft_id"):
                draft = self._call(READ, {"id": row["draft_id"]})["draftOrder"]
            else:
                # The create reply was lost. Locate this exact tagged draft, never create again.
                draft, = self._call(FIND, {"filter": "tag:" + row["tag"]})["draftOrders"]["nodes"]
            result = verify(draft, row, self.account["domain"])
            return draft["id"], result
        except (TypeError, KeyError, ValueError, AttributeError):
            raise unverified() from None
