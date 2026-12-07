import { products } from "../_shared/products.js";

const categories = {
  "skin-care": {
    title: "Skin Care",
    catalogueCategory: "Beauty & Skincare",
    description: "Browse face washes, serums, moisturisers and sunscreens from Awin Enterprises. Compare pack sizes and see ordering details, with delivery across India.",
    guide: "Start with the product type you need. Compare face washes for cleansing, serums and gels for your routine, or sunscreens by their listed SPF and pack size. Open a product for its directions and current availability.",
    groups: [
      ["Face washes & cleansers", /face-wash|cleansing-milk/],
      ["Serums, toners & gels", /serum|toner|rose-water|moisturising-gel|hydra-boost/],
      ["Moisturisers & creams", /cold-cream|winter-care|body-lotion|moisturising-lotion|fruit-cream|under-eye-cream|anti-wrinkle-cream/],
      ["Sunscreen", /sunscreen|sun-screen/],
      ["Face packs & scrubs", /face-pack|scrub/]
    ],
    featured: ["papaya-face-wash-120ml", "vitamin-c-serum", "sunscreen-spf-50", "winter-care-cream"],
    related: "hair-care"
  },
  "hair-care": {
    title: "Hair Care",
    catalogueCategory: "Hair & Grooming",
    description: "Browse shampoos, conditioners, hair oils and scalp serums from Awin Enterprises. Compare pack sizes and see ordering details, with delivery across India.",
    guide: "Compare shampoos by pack size, then look at conditioners, oils or serums for the rest of your routine. Individual product pages show directions, pricing and availability.",
    groups: [
      ["Shampoos & conditioners", /shampoo|conditioner/],
      ["Hair oils", /hair-oil/],
      ["Serums & hair packs", /hair-serum|hena-hair-pack/]
    ],
    featured: ["anti-dandruff-shampoo", "prevent-hair-fall-shampoo", "hair-conditioner", "advance-hair-serum"],
    related: "skin-care"
  }
};

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[character]));
}

function productCard(product) {
  return `<li><a class="card" href="/products/${encodeURIComponent(product.slug)}">
    <img src="/images/product-thumbnails/${product.id}.webp" width="176" height="176" loading="lazy" decoding="async" alt="">
    <span class="name">${escapeHtml(product.name)}</span>
    <span class="pack">${escapeHtml(product.pack)}</span>
  </a></li>`;
}

function productGroup(title, items) {
  return `<section><h2>${escapeHtml(title)}</h2><ul class="grid">${items.map(productCard).join("")}</ul></section>`;
}

export function onRequestGet({ params }) {
  const slug = params.slug;
  if (!Object.hasOwn(categories, slug)) {
    return new Response("Category not found", { status: 404 });
  }

  const category = categories[slug];
  const items = products.filter((product) => product.category === category.catalogueCategory);
  const featured = category.featured.map((slug) => items.find((product) => product.slug === slug)).filter(Boolean);
  const groups = category.groups.map(([title, pattern]) => {
    const matches = items.filter((product) => !category.featured.includes(product.slug) && pattern.test(product.slug))
      .sort((first, second) => first.name.localeCompare(second.name, "en-IN"));
    return matches.length ? productGroup(title, matches) : "";
  }).join("");

  return new Response(`<!doctype html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${category.title} Products | Awin Enterprises</title>
<meta name="description" content="${escapeHtml(category.description)}">
<link rel="canonical" href="https://awinenterprises.in/categories/${slug}">
<style>
:root{color-scheme:light;color:#17211b;background:#f7faf6;font-family:system-ui,sans-serif}
*{box-sizing:border-box}body{margin:0}a{color:#14532d}
header,main,footer{max-width:70rem;margin:auto;padding:1.2rem}
header,footer{display:flex;flex-wrap:wrap;gap:.75rem 1.25rem;align-items:center}
header>a{font-weight:750}nav{line-height:1.6}
h1{font-size:clamp(2rem,5vw,3.25rem);margin:.85rem 0 .4rem}
p{max-width:65ch;line-height:1.6;color:#45554b}
section{margin-top:2rem}h2{margin:0 0 .85rem}
.grid{padding:0;margin:0;list-style:none;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,9.4rem),1fr));gap:.8rem}
.grid li{min-width:0}.card{display:flex;flex-direction:column;height:100%;background:#fff;border:1px solid #dce7db;border-radius:.8rem;padding:.65rem;text-decoration:none}
.card:hover,.card:focus-visible{border-color:#166534;text-decoration:underline}
.card img{width:100%;height:auto;aspect-ratio:1;object-fit:contain;border-radius:.45rem;background:#fff}
.name{margin-top:.45rem;font-weight:700;overflow-wrap:anywhere}.pack{font-size:.9rem;color:#45554b}
</style>
</head>
<body>
<header><a href="/">Awin Enterprises</a><a href="/catalogue">All products</a></header>
<main>
<nav aria-label="Breadcrumb"><a href="/">Home</a> / <a href="/catalogue">Catalogue</a> / <span aria-current="page">${category.title}</span></nav>
<h1>${category.title} Products</h1>
<p>${escapeHtml(category.guide)}</p>
${featured.length ? productGroup("Featured products", featured) : ""}
${groups}
</main>
<footer><a href="/categories/${category.related}">Browse ${categories[category.related].title}</a><a href="/catalogue">See the full catalogue</a><a href="/buying-guide">Product buying guide</a></footer>
</body>
</html>`, { headers: { "Content-Type": "text/html; charset=utf-8" } });
}
