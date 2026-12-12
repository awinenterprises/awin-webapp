import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { webcrypto } from "node:crypto";
globalThis.crypto ??= webcrypto;
const productsSource = await readFile(new URL("../functions/_shared/products.js", import.meta.url), "utf8");
const productsURL = "data:text/javascript;base64," + Buffer.from(productsSource).toString("base64");
async function loadEndpoint(filename) {
  const source = await readFile(new URL("../functions/api/" + filename, import.meta.url), "utf8");
  const rewritten = source.replace('import { products } from "../_shared/products.js";', 'import { products } from "' + productsURL + '";');
  return import("data:text/javascript;base64," + Buffer.from(rewritten).toString("base64"));
}
const quote = await loadEndpoint("checkout-quote.js");
const verify = await loadEndpoint("verify-checkout-quote.js");
const env = { CHECKOUT_SIGNING_SECRET: "test-only-not-a-production-secret-0123456789abcdef" };
async function post(handler, body, settings = env) {
  const request = new Request("https://example.test/api", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body) });
  const response = await handler({ request, env: settings });
  return { status: response.status, data: await response.json() };
}
test("₹1 client price ignored, ₹270 server price enforced", async () => {
  const r = await post(quote.onRequestPost, { items: [{ id: 1, quantity: 1, price: 1 }], subtotal: 1 });
  assert.equal(r.status, 200); assert.equal(r.data.subtotal, 270); assert.equal(r.data.items[0].unitPrice, 270);
  const v = await post(verify.onRequestPost, { signedQuote: r.data.signedQuote });
  assert.equal(v.data.valid, true); assert.equal(v.data.subtotal, 270); assert.equal(v.data.orderAccepted, false);
});
test("tampered signed payload rejected", async () => {
  const r = await post(quote.onRequestPost, { items: [{ id: 1, quantity: 1 }] });
  const changed = { ...r.data.signedQuote, payload: r.data.signedQuote.payload.replace('"subtotal":270', '"subtotal":1') };
  const v = await post(verify.onRequestPost, { signedQuote: changed });
  assert.equal(v.status, 400); assert.equal(v.data.valid, false);
});
test("expired signed quote rejected", async () => {
  const r = await post(quote.onRequestPost, { items: [{ id: 1, quantity: 1 }] });
  const payload = JSON.parse(r.data.signedQuote.payload); payload.expiresAt = Date.now() - 1000;
  const raw = JSON.stringify(payload);
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(env.CHECKOUT_SIGNING_SECRET), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const signature = Buffer.from(await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(raw))).toString("base64url");
  const v = await post(verify.onRequestPost, { signedQuote: { payload: raw, signature } });
  assert.equal(v.status, 400); assert.equal(v.data.valid, false);
});
test("missing signing secret fails closed", async () => {
  const r = await post(quote.onRequestPost, { items: [{ id: 1, quantity: 1 }] }, {});
  assert.equal(r.status, 503);
});
test("invalid quantities and duplicates rejected", async () => {
  for (const items of [[{ id: 1, quantity: 0 }], [{ id: 1, quantity: 1 }, { id: 1, quantity: 1 }]]) {
    const r = await post(quote.onRequestPost, { items }); assert.equal(r.status, 400);
  }
});
