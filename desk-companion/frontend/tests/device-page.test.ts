import test from "node:test";
import assert from "node:assert/strict";
import { devicePage } from "../src/workspace/devicePage.ts";

test("only a reviewed HTTPS destination can be opened locally", () => {
  const sites = ["https://books.toscrape.com"];
  assert.equal(
    devicePage(sites[0] + "/catalogue/page-1.html", sites),
    sites[0] + "/catalogue/page-1.html",
  );
  assert.equal(
    devicePage(sites[0] + "/checkout?session=hidden#token", sites),
    sites[0] + "/",
  );
  for (const candidate of [
    "https://books.toscrape.com.example.org/login",
    "https://me@books.toscrape.com",
    "javascript:alert(1)",
    "http://books.toscrape.com",
    "https://books.toscrape.com\\@elsewhere.org",
    "https://books.toscrape.com:8000/path",
    "demo:checkout",
  ])
    assert.equal(devicePage(candidate, sites), null);
  for (const address of [
    "https://localhost",
    "https://alice.local",
    "https://127.0.0.1",
    "https://[::1]",
  ])
    assert.equal(devicePage(address, [address]), null);
});
