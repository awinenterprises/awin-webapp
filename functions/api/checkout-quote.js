import { products } from "../_shared/products.js";
const catalog = Object.fromEntries(products.map(product => [String(product.id), product]));
const encoder = new TextEncoder();
const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" }
});
const b64url = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
async function sign(secret, data) {
  const key = await crypto.subtle.importKey("raw", encoder.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return b64url(await crypto.subtle.sign("HMAC", key, encoder.encode(data)));
}
export async function onRequestPost({ request, env }) {
  const secret = env?.CHECKOUT_SIGNING_SECRET;
  if (typeof secret !== "string" || secret.length < 32) return json({ error: "Checkout verification unavailable" }, 503);
  if ((Number(request.headers.get("content-length")) || 0) > 8192) return json({ error: "Request too large" }, 413);
  let payload;
  try { payload = await request.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  const items = payload?.items;
  if (!Array.isArray(items) || items.length < 1 || items.length > 30) return json({ error: "Invalid cart" }, 400);
  const seen = new Set();
  let subtotal = 0;
  const pricedItems = [];
  for (const item of items) {
    if (!item || !Number.isSafeInteger(item.id) || !Number.isSafeInteger(item.quantity) || item.quantity < 1 || item.quantity > 20 || seen.has(item.id))
      return json({ error: "Invalid product or quantity" }, 400);
    seen.add(item.id);
    const product = catalog[String(item.id)];
    if (!product || !Number.isSafeInteger(product.price) || product.price < 1) return json({ error: "Product unavailable" }, 400);
    const lineTotal = product.price * item.quantity;
    subtotal += lineTotal;
    pricedItems.push({ id: product.id, name: product.name, pack: product.pack, quantity: item.quantity, unitPrice: product.price, lineTotal });
  }
  if (!Number.isSafeInteger(subtotal) || subtotal < 1) return json({ error: "Invalid total" }, 400);
  const expiresAt = Date.now() + 5 * 60 * 1000;
  const quoteId = crypto.randomUUID();
  const signedPayload = JSON.stringify({ v: 1, quoteId, expiresAt, currency: "INR", items: pricedItems.map(({ id, quantity, unitPrice }) => [id, quantity, unitPrice]), subtotal });
  const signature = await sign(secret, signedPayload);
  // A signed quote is not an accepted order. A trusted server endpoint must verify
  // signature, expiry, current catalog prices and payment before order acceptance.
  return json({ items: pricedItems, subtotal, currency: "INR", priceVerified: true, paymentVerified: false, orderAccepted: false, signedQuote: { payload: signedPayload, signature, expiresAt } });
}
export function onRequestGet() { return json({ error: "Method not allowed" }, 405); }
