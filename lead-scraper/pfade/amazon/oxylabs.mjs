/**
 * Oxylabs access for both API generations.
 *
 *   Web API (current):      webapi.oxylabs.io, one Bearer key (OXYLABS_API_KEY)
 *   Web Scraper API (old):  realtime.oxylabs.io, API user + password (OXYLABS_USER / OXYLABS_PASS)
 *
 * The scripts build request bodies in the old format ({source, url | query, domain, parse, context}). For the Web API they
 * are translated here, and its answer is handed back in the old shape (results[].content), so nothing else has to change.
 */
export function oxylabsZugang(env) {
  const key = env.OXYLABS_API_KEY ?? null;
  const user = env.OXYLABS_USER ?? env.OXYLABS_USERNAME, pass = env.OXYLABS_PASS ?? env.OXYLABS_PASSWORD;
  if (key) return { modus: "webapi", basis: (env.OXYLABS_WEBAPI_URL || "https://webapi.oxylabs.io").replace(/\/+$/, ""),
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${key}` } };
  if (user && pass) return { modus: "classic", url: env.OXYLABS_URL || "https://realtime.oxylabs.io/v1/queries",
    headers: { "Content-Type": "application/json", Authorization: "Basic " + Buffer.from(`${user}:${pass}`).toString("base64") } };
  return null;
}

const PFAD = { amazon: "/v1/scrape/amazon", amazon_product: "/v1/scrape/amazon/product", amazon_sellers: "/v1/scrape/amazon/sellers", amazon_search: "/v1/scrape/amazon/search" };

// -> { url, init } for fetch(). The Web API rejects unknown fields with 400, so only its own fields are sent.
export function oxylabsAnfrage(z, body) {
  if (z.modus === "classic") return { url: z.url, init: { method: "POST", headers: z.headers, body: JSON.stringify(body) } };
  const pfad = PFAD[body.source];
  if (!pfad) throw new Error(`Oxylabs Web API: Quelle „${body.source}“ wird nicht unterstützt`);
  const out = { output: ["json"] };
  if (body.source === "amazon") out.url = body.url;
  else { out.query = body.query; out.domain = body.domain ?? "de"; }
  if (body.source === "amazon_search") {
    const mid = (body.context ?? []).find((c) => c?.key === "merchant_id")?.value;
    if (mid) out.merchant_id = mid;
    if (body.start_page) out.start_page = body.start_page;
    if (body.pages) out.pages = body.pages;
  }
  return { url: z.basis + pfad, init: { method: "POST", headers: z.headers, body: JSON.stringify(out) } };
}

// the Web API puts the parsed page into results[].json, the old API into results[].content
export function oxylabsAntwort(j) {
  if (Array.isArray(j?.results)) for (const r of j.results) if (r && r.content == null && r.json != null) r.content = r.json;
  return j;
}
