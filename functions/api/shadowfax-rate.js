// Shadowfax production rate quote. Never expose the API token to the browser.
export async function onRequestGet({ request, env }) {
  const json = (body, status = 200) => new Response(JSON.stringify(body), {
    status, headers: { "Content-Type": "application/json", "Cache-Control": "no-store" }
  });
  try {
    const origin = "456010";
    const params = new URL(request.url).searchParams;
    const pin = String(params.get("pincode") ?? "").trim();
    const weight = Number(params.get("weightKg") ?? 1);
    if (!/^[1-9][0-9]{5}$/.test(pin) || !Number.isFinite(weight) || weight <= 0 || weight > 2)
      return json({ error: "Enter a valid 6-digit PIN and weight up to 2 kg." }, 400);
    if (!env.SHADOWFAX_PRODUCTION_TOKEN) return json({ error: "Production rate service is not configured." }, 503);
    if (params.get("check") === "coverage") {
      const lookup = new URL("https://dale.shadowfax.in/api/v1/clients/serviceability/");
      lookup.searchParams.set("service", "customer_delivery");
      lookup.searchParams.set("pincodes", pin);
      const [postal, result] = await Promise.all([fetch("https://api.postalpincode.in/pincode/" + pin, {
        signal: AbortSignal.timeout(6500)
      }), fetch(lookup, {
        signal: AbortSignal.timeout(8000),
        headers: { Authorization: "Token " + env.SHADOWFAX_PRODUCTION_TOKEN }
      })]);
      if (!postal.ok) return json({ error: "Postal PIN lookup unavailable." }, 502);
      const postalResult = (await postal.json())?.[0];
      if (postalResult?.Status === "Error" && /no records found/i.test(postalResult.Message ?? "")) {
        return json({ available: false, destinationPincode: pin, reason: "unknown_pin" });
      }
      if (postalResult?.Status !== "Success" || !Array.isArray(postalResult.PostOffice) ||
          !postalResult.PostOffice.some(office => String(office.Pincode) === pin)) {
        return json({ error: "Postal PIN could not be verified." }, 502);
      }
      if (!result.ok) return json({ error: "Carrier coverage lookup unavailable." }, 502);
      const body = await result.json();
      const entries = Array.isArray(body) ? body : body?.results;
      if (!Array.isArray(entries)) return json({ error: "Invalid carrier coverage response." }, 502);
      const tier = env.SHADOWFAX_DELIVERY_TIER || "Regular";
      const available = entries.some(item => String(item.code) === pin &&
        Array.isArray(item.services) && item.services.includes(tier));
      return json({ available, destinationPincode: pin });
    }
    const response = await fetch("https://dale.shadowfax.in/api/v1/clients/rate_calculator/", {
      method: "POST",
      signal: AbortSignal.timeout(8000),
      headers: { "Authorization": "Token " + env.SHADOWFAX_PRODUCTION_TOKEN, "Content-Type": "application/json" },
      body: JSON.stringify({ origin_pincode: Number(origin), destination_pincode: Number(pin), service: "forward", weight })
    });
    const quote = await response.json().catch(() => ({}));
    if (!response.ok) return json({ error: "Carrier quote unavailable.", status: response.status }, 502);
    if (quote.message !== "Success" || quote.shipping_rate == null || quote.gst == null)
      return json({ available: false, message: "Rate unavailable for this PIN pair." });
    const base = Number(quote.shipping_rate), gst = Number(quote.gst);
    if (!Number.isFinite(base) || !Number.isFinite(gst) || base < 0 || gst < 0)
      return json({ error: "Invalid carrier quote." }, 502);
    const totalPaise = Math.round((base + gst) * 100);
    const deliveryFee = Math.ceil(totalPaise / 1000) * 10;
    return json({ available: true, originPincode: origin, destinationPincode: pin, zone: quote.zone,
      baseRate: base, gst, total: totalPaise / 100, deliveryFee, environment: "production" });
  } catch {
    return json({ error: "Unable to calculate rate right now." }, 502);
  }
}
