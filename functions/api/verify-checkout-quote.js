import { products } from "../_shared/products.js";
const catalog = new Map(products.map(p => [p.id, p]));
const encoder = new TextEncoder();
const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" } });
const b64url = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
async function signature(secret, payload) {
  const key = await crypto.subtle.importKey("raw", encoder.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return b64url(await crypto.subtle.sign("HMAC", key, encoder.encode(payload)));
}
export async function onRequestPost({ request, env }) {
  const secret = env?.CHECKOUT_SIGNING_SECRET;
  if (typeof secret !== "string" || secret.length < 32) return json({ valid: false, error: "Verification unavailable" }, 503);
  if ((Number(request.headers.get("content-length")) || 0) > 8192) return json({ valid: false }, 413);
  let input;
  try { input = await request.json(); } catch { return json({ valid: false }, 400); }
  const payload = input?.signedQuote?.payload;
  const provided = input?.signedQuote?.signature;
  if (typeof payload !== "string" || payload.length > 6000 || typeof provided !== "string" || !/^[A-Za-z0-9_-]{43}$/.test(provided)) return json({ valid: false }, 400);
  const expected = await signature(secret, payload);
  const a = encoder.encode(expected), b = encoder.encode(provided);
  let difference = 0;
  for (let i = 0; i < a.length; i++) difference |= a[i] ^ b[i];
  if (difference !== 0) return json({ valid: false, error: "Invalid signature" }, 400);
  let quote;
  try { quote = JSON.parse(payload); } catch { return json({ valid: false }, 400); }
  if (quote.v !== 1 || typeof quote.quoteId !== "string" || !/^[0-9a-f-]{36}$/i.test(quote.quoteId) ||
      !Number.isSafeInteger(quote.expiresAt) || quote.expiresAt <= Date.now() || quote.expiresAt > Date.now() + 300000 ||
      quote.currency !== "INR" || !Array.isArray(quote.items) || quote.items.length < 1 || quote.items.length > 30) return json({ valid: false, error: "Expired or invalid quote" }, 400);
  const seen = new Set();
  let subtotal = 0;
  for (const row of quote.items) {
    if (!Array.isArray(row) || row.length !== 3) return json({ valid: false }, 400);
    const [id, qty, price] = row;
    const product = catalog.get(id);
    if (!Number.isSafeInteger(id) || !Number.isSafeInteger(qty) || qty < 1 || qty > 20 ||
        seen.has(id) || !product || product.price !== price) return json({ valid: false, error: "Catalog mismatch" }, 400);
    seen.add(id);
    subtotal += price * qty;
  }
  if (!Number.isSafeInteger(subtotal) || subtotal !== quote.subtotal || subtotal < 1) return json({ valid: false }, 400);
  return json({ valid: true, quoteId: quote.quoteId, subtotal, currency: "INR", expiresAt: quote.expiresAt, paymentVerified: false, orderAccepted: false });
}
export function onRequestGet() { return json({ error: "Method not allowed" }, 405); }
