import { products } from "../_shared/products.js";
const catalog = Object.fromEntries(products.map(product => [String(product.id), product]));

const json = (body, status = 200) => new Response(JSON.stringify(body), {
  status,
  headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" }
});

export async function onRequestPost({ request }) {
  if ((Number(request.headers.get("content-length")) || 0) > 8192) return json({ error: "Request too large" }, 413);
  let payload;
  try { payload = await request.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  const items = payload?.items;
  if (!Array.isArray(items) || items.length < 1 || items.length > 30) return json({ error: "Invalid cart" }, 400);
  const seen = new Set();
  let subtotal = 0;
  const pricedItems = [];
  for (const item of items) {
    if (!item || !Number.isSafeInteger(item.id) || !Number.isSafeInteger(item.quantity) || item.quantity < 1 || item.quantity > 20 || seen.has(item.id)) {
      return json({ error: "Invalid product or quantity" }, 400);
    }
    seen.add(item.id);
    const product = catalog[String(item.id)];
    if (!product || !Number.isSafeInteger(product.price) || product.price < 1) return json({ error: "Product unavailable" }, 400);
    const lineTotal = product.price * item.quantity;
    subtotal += lineTotal;
    pricedItems.push({ id: product.id, name: product.name, pack: product.pack, quantity: item.quantity, unitPrice: product.price, lineTotal });
  }
  if (!Number.isSafeInteger(subtotal) || subtotal < 1) return json({ error: "Invalid total" }, 400);
  // Shipping quote is not authoritative for postcode-dependent courier rates.
  return json({ items: pricedItems, subtotal, currency: "INR", priceVerified: true, paymentVerified: false, orderAccepted: false });
}

export function onRequestGet() { return json({ error: "Method not allowed" }, 405); }
