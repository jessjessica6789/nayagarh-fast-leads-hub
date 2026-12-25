#!/usr/bin/env python3
"""Static site builder (standard library only).
  python build.py             full build into dist/
  python build.py --columns   show how data.csv headers were matched
  LIMIT=100 python build.py   quick test build
  DATA_DATE=2026-12-20        date the rates were last actually checked
"""
import csv, html, json, os, re, shutil, sys, datetime
from collections import defaultdict
from urllib.parse import quote

BASE_URL = os.environ.get("BASE_URL", "https://nayagarh-fast-leads-hub.onrender.com").rstrip("/")
CSV_PATH = os.environ.get("CSV_PATH", "data.csv")
OUT = "dist"
CFG = {"brandName": "Nayagarh Verified Services & Quotes Hub",
       "tagline": "Verified Nayagarh Rates, Instant Cost Calculators & 2-Tap WhatsApp Quotes",
       "customDomain": "https://nayagarh-fast-leads-hub.onrender.com",
       "leadWhatsappNumber": "919827060887", "vendorRentWhatsapp": "919827060887",
       "promoCode": "NYG150", "discountInr": 150, "accentColor": "#059669", "defaultTheme": "light"}
TOWNS = ["Nayagarh", "Khandapada", "Odagaon", "Ranpur", "Daspalla", "Bhapur"]

# Accepted header names per field (case, spaces and dashes are ignored).
ALIASES = {
 "slug": "slug url_slug page_slug", "service": "service_name service", "category": "category category_name service_category",
 "cslug": "category_slug", "locality": "locality area locality_name", "pin": "pincode pin_code postal_code pin",
 "h1": "h1 h1_title page_h1", "title": "meta_title title seo_title", "desc": "meta_description description",
 "capsule": "direct_ai_answer_capsule ai_answer_capsule", "cost": "detailed_cost_breakdown cost_breakdown",
 "market": "local_market_analysis market_analysis",
}
for i in (1, 2, 3):
    ALIASES[f"pn{i}"] = f"pkg_{i}_name package_{i}_name pkg_{i}_title"
    ALIASES[f"pp{i}"] = f"pkg_{i}_price pkg_{i}_rate pkg_{i}_price_inr pkg_{i}_inr package_{i}_price"
    ALIASES[f"p{i}"] = f"pkg_{i} package_{i}"
    ALIASES[f"q{i}"] = f"faq_{i}_q faq_{i}_question faq{i}_q faq_q{i}"
    ALIASES[f"a{i}"] = f"faq_{i}_a faq_{i}_answer faq{i}_a faq_a{i}"
    ALIASES[f"f{i}"] = f"faq_{i} faq{i}"

def norm(s): return re.sub(r"[^a-z0-9]+", "_", s.strip().lower()).strip("_")
def slugify(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:110]
def e(s): return html.escape(str(s), quote=True)
def clip(s, n): return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "..."
def money(n): return f"₹{n:,}"

def number(s):
    found = re.findall(r"\d[\d,]*(?:\.\d+)?", s or "")
    return int(float(found[0].replace(",", ""))) if found else 0

def write(name, text):
    with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
        f.write(text)

def load():
    if not os.path.exists(CSV_PATH):
        sys.exit(f"ERROR: {CSV_PATH} not found. Put it next to build.py.")
    csv.field_size_limit(10**7)
    limit = int(os.environ.get("LIMIT", "0"))
    with open(CSV_PATH, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        heads = {norm(h): h for h in reader.fieldnames or []}
        col = {k: next((heads[a] for a in v.split() if a in heads), None) for k, v in ALIASES.items()}
        if "--columns" in sys.argv:
            print("CSV headers:", reader.fieldnames)
            for k, v in col.items(): print(f"  {k:8} <- {v}")
            sys.exit()
        missing = [k for k in ("service", "category", "locality") if not col[k]]
        missing += [f"package {i} price" for i in (1, 2, 3) if not (col[f"pp{i}"] or col[f"p{i}"])]
        if missing:
            sys.exit(f"ERROR: columns not found: {missing}\nHeaders: {reader.fieldnames}\nAdd your names to ALIASES.")
        rows, used, skipped = [], set(), 0
        for raw in reader:
            g = lambda k: (raw.get(col[k]) or "").strip() if col[k] else ""
            r = {k: g(k) for k in ("service", "category", "locality", "pin", "h1", "title", "desc", "capsule", "cost", "market")}
            pk = []
            for i in (1, 2, 3):
                combo = g(f"p{i}")
                price = number(g(f"pp{i}"))
                if not price and combo:
                    m = re.findall(r"(?:₹|Rs\.?|INR)\s*([\d,]+)", combo) or re.findall(r"(\d[\d,]{2,})", combo)
                    price = number(m[-1]) if m else 0
                name = g(f"pn{i}") or re.split(r"[:|₹]| - |\bRs\b", combo)[0].strip() or f"Package {i}"
                if price: pk.append((name[:80], price))
            if not (r["service"] and r["locality"] and r["category"] and pk):
                skipped += 1
                continue
            faqs = []
            for i in (1, 2):
                q, a = g(f"q{i}"), g(f"a{i}")
                if not (q and a):
                    parts = re.split(r"\||(?<=\?)\s+", g(f"f{i}"), maxsplit=1)
                    if len(parts) == 2: q, a = parts
                if q and a: faqs.append((q.strip(), a.strip()))
            slug = slugify(g("slug").split("/")[-1].removesuffix(".html") or f"{r['service']}-{r['locality']}-{r['pin']}") or "page"
            if slug in ("index", "all-guides") or slug.startswith(("hub-", "area-", "guides-")): slug = "p-" + slug
            base, n = slug, 2
            while slug in used:
                slug, n = f"{base}-{n}", n + 1
            used.add(slug)
            r.update(slug=slug, pk=pk, faqs=faqs, cslug=slugify(g("cslug") or r["category"]) or "other")
            rows.append(r)
            if limit and len(rows) >= limit: break
    if skipped: print(f"Skipped {skipped} rows lacking service, locality, category or price.")
    if not rows: sys.exit("ERROR: no usable rows.")
    return rows

CSS = """
:root{--a:#059669;--bg:#eef3f1;--card:rgba(255,255,255,.82);--ink:#0f172a;--mute:#475569;--line:#cbd8d3}
[data-theme=dark]{--bg:#0b1513;--card:rgba(21,37,34,.85);--ink:#ecfdf5;--mute:#a7bdb5;--line:#29433c;color-scheme:dark}
*{box-sizing:border-box;margin:0;padding:0}
body{font:16px/1.6 system-ui,sans-serif;background:var(--bg);color:var(--ink);padding-bottom:90px;overflow-wrap:anywhere}
a{color:inherit}
header{position:sticky;top:0;z-index:5;display:flex;gap:8px;align-items:center;justify-content:space-between;padding:10px 16px;background:var(--card);backdrop-filter:blur(14px);border-bottom:1px solid var(--line)}
header a{font-weight:800;text-decoration:none;line-height:1.25}
button,input,select{font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
button{cursor:pointer}
input,select{width:100%;margin-top:8px}
main{max-width:1040px;margin:auto;padding:14px;display:grid;gap:14px;grid-template-columns:repeat(6,minmax(0,1fr))}
.box{grid-column:span 6;background:var(--card);border:1px solid var(--line);border-radius:18px;padding:18px}
@media(min-width:760px){.half{grid-column:span 3}.third{grid-column:span 2}.wide{grid-column:span 4}}
h1{font-size:clamp(1.5rem,5vw,2.3rem);line-height:1.2;letter-spacing:-.02em;margin-bottom:10px}
h2{font-size:1.15rem;margin-bottom:8px}
.fresh{font-size:.85rem;color:var(--mute);grid-column:span 6}
.cta{display:block;width:100%;text-align:center;text-decoration:none;font-weight:700;background:var(--a);color:#fff;border:0;border-radius:12px;padding:14px;margin-top:12px}
.pill{display:block;width:100%;text-align:left;margin-top:8px}
.pill[aria-pressed=true]{border:2px solid var(--a)}
.bar{height:8px;border-radius:9px;background:var(--line);overflow:hidden}
.bar i{display:block;height:100%;background:var(--a)}
.scroll{overflow-x:auto}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:8px;border-bottom:1px solid var(--line)}
details{border-top:1px solid var(--line);padding:10px 0}
summary{cursor:pointer;font-weight:600}
ul{list-style:none}
li{padding:5px 0}
.mute{color:var(--mute);font-size:.9rem}
.sticky{position:fixed;bottom:0;left:0;right:0;margin:0;border-radius:0;z-index:6}
@media(min-width:760px){.sticky{display:none}}
footer{text-align:center;padding:20px}
:focus-visible{outline:3px solid var(--a);outline-offset:2px}
"""

JS = r"""
(function(){
var C=Object.assign({},window.NYG||{});
try{Object.assign(C,JSON.parse(sessionStorage.getItem('nygPreview')||'{}'))}catch(_){}
var $=function(s){return document.querySelector(s)},$$=function(s){return document.querySelectorAll(s)};
var P=window.PAGE,pick=0;
function clean(s){return String(s).replace(/[\u2600-\u27BF\uFE0F\u200D]|[\uD800-\uDFFF]/g,'').trim()}
function rs(n){return 'Rs '+n.toLocaleString('en-IN')}
function off(n){return Math.max(0,n-Number(C.discountInr||0))}
function page(){var u=new URL(window.location.href);u.searchParams.delete('admin');return u.href}
function wa(num,msg){return 'https://api.whatsapp.com/send?phone='+String(num).replace(/\D/g,'')+'&text='+encodeURIComponent(msg)}
function tap1(){return 'FAST LEAD (1-TAP) - '+C.promoCode+' | Service: '+P.s+' | Area: '+P.l+' ('+P.p+') | Page Link: '+page()}
function tap2(){var k=P.k[pick];return ['NEW NAYAGARH LEAD - '+C.promoCode,'Service: '+P.s,'Area: '+P.l+' ('+P.p+')',
'Selected Package: '+k[0]+' - '+rs(off(k[1])),'Customer Name: '+(clean($('#nm').value)||'Not given'),
'Landmark/Chowk: '+(clean($('#lm').value)||'Not given'),'Source URL: '+page()].join('\n')}
function paint(){
 document.documentElement.style.setProperty('--a',C.accentColor);
 $$('[data-brand]').forEach(function(x){x.textContent=C.brandName});
 $$('[data-off]').forEach(function(x){x.textContent='₹'+C.discountInr});
 $$('[data-price]').forEach(function(x){x.textContent='₹'+off(+x.dataset.price).toLocaleString('en-IN')});
 $$('[data-code]').forEach(function(x){x.textContent=C.promoCode});
 if(!P)return;
 $$('[data-tap1]').forEach(function(x){x.href=wa(C.leadWhatsappNumber,tap1())});
 $('#rent').href=wa(C.vendorRentWhatsapp,'RENT THIS PAGE | Category: '+P.c+' | Area: '+P.l+' ('+P.p+') | Page Link: '+page());
}
var theme=C.defaultTheme;try{theme=localStorage.getItem('nygTheme')||theme}catch(_){}
function setTheme(t){theme=t;document.documentElement.dataset.theme=t;try{localStorage.setItem('nygTheme',t)}catch(_){}}
setTheme(theme);
$('#theme').onclick=function(){setTheme(theme==='dark'?'light':'dark')};
var now=new Date();
var fmt={timeZone:'Asia/Kolkata',day:'numeric',month:'long',year:'numeric'};
var label=new Intl.DateTimeFormat('en-IN',fmt).format(now);
var parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now);
var iso=parts.find(function(x){return x.type==='year'}).value+'-'+parts.find(function(x){return x.type==='month'}).value+'-'+parts.find(function(x){return x.type==='day'}).value;
var f=$('#today');if(f)f.textContent=label;
var r=$('#rates-updated');if(r){r.textContent=label;r.setAttribute('datetime',iso);}
$$('.pill').forEach(function(b){b.onclick=function(){pick=+b.dataset.i;$$('.pill').forEach(function(o){o.setAttribute('aria-pressed',o===b)})}});
if(P)$('#send').onclick=function(){window.location.href=wa(C.leadWhatsappNumber,tap2())};
var q=$('#find');
if(q){var idx,loading;
 function show(){if(!idx)return;var w=q.value.toLowerCase().split(/\s+/).filter(Boolean),out=$('#hits');out.textContent='';if(!w.length)return;
  for(var i=0,n=0;i<idx.r.length&&n<12;i++){var r=idx.r[i],t=idx.s[r[0]]+' in '+idx.l[r[1]],h=t.toLowerCase();
   if(w.every(function(x){return h.indexOf(x)>-1})){var li=document.createElement('li'),a=document.createElement('a');a.href=r[2]+'.html';a.textContent=t;li.appendChild(a);out.appendChild(li);n++}}
  if(!out.children.length)out.textContent='No match. Try a shorter service or area name.'}
 q.oninput=function(){if(!loading)loading=fetch('search-index.json').then(function(r){return r.json()}).then(function(d){idx=d;show()}).catch(function(){loading=null});show()}}
function studio(){
 if($('#studio'))return;
 var box=document.createElement('section');box.id='studio';box.className='box';
 box.innerHTML='<h2>Owner Studio</h2><p class="mute">Preview changes this browser tab only. To go live, download config.js, replace it and redeploy. A build overwrites it, so also edit CFG in build.py.</p>';
 var keys=['brandName','leadWhatsappNumber','vendorRentWhatsapp','promoCode','discountInr','customDomain','accentColor'],inp={};
 keys.forEach(function(k){var l=document.createElement('label'),i=document.createElement('input');l.textContent=k;i.value=C[k];l.appendChild(i);box.appendChild(l);inp[k]=i});
 function read(){keys.forEach(function(k){C[k]=k==='discountInr'?Math.max(0,parseInt(inp[k].value,10)||0):inp[k].value.trim()})}
 function btn(t,fn){var b=document.createElement('button');b.className='cta';b.textContent=t;b.onclick=fn;box.appendChild(b)}
 btn('Preview changes',function(){read();try{sessionStorage.setItem('nygPreview',JSON.stringify(C))}catch(_){}paint()});
 btn('Download Ready config.js',function(){read();var a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['window.NYG='+JSON.stringify(C,null,2)+';\n'],{type:'text/javascript'}));a.download='config.js';a.click()});
 $('main').prepend(box);box.scrollIntoView();
}
$('#owner').onclick=studio;
paint();
if(new URLSearchParams(location.search).get('admin')==='1')studio();
})();
"""

def ld(obj):
    return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c") + "</script>"

def shell(name, title, desc, body, extra=""):
    url = f"{BASE_URL}/" if name == "index.html" else f"{BASE_URL}/{name}"
    return f"""<!doctype html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(clip(title, 65))}</title><meta name="description" content="{e(clip(desc, 155))}"><link rel="canonical" href="{e(url)}">
<meta property="og:title" content="{e(title)}"><meta property="og:url" content="{e(url)}"><link rel="stylesheet" href="styles.css">{extra}</head><body>
<header><a href="index.html" data-brand>{e(CFG['brandName'])}</a><button id="theme" aria-label="Switch dark or light mode">◐</button></header>
<main>{body}</main><footer class="mute"><a href="all-guides.html">All guides</a> <button id="owner">⚙ Owner Studio</button></footer>
<script src="config.js"></script><script src="app.js"></script></body></html>"""

def links(items):
    return "<ul>" + "".join(f'<li><a href="{e(h)}">{e(t)}</a></li>' for h, t in items) + "</ul>"

def label(r): return f"{r['service']} in {r['locality']}" + (f" ({r['pin']})" if r['pin'] else "")

def page(r, related, data_date):
    s, l, p, c = r["service"], r["locality"], r["pin"], r["category"]
    name = r["slug"] + ".html"; url = f"{BASE_URL}/{name}"; d = CFG["discountInr"]
    h1 = r["h1"] or f"{s} rates in {l}, Nayagarh" + (f" {p}" if p else "")
    low = min(x[1] for x in r["pk"]); high = max(x[1] for x in r["pk"])
    capsule = r["capsule"] or f"{s} in {l} is listed from {money(low)} to {money(high)}. Confirm scope and final price on WhatsApp before booking."
    static = f"https://api.whatsapp.com/send?phone={CFG['leadWhatsappNumber']}&text=" + quote(
        f"FAST LEAD (1-TAP) - {CFG['promoCode']} | Service: {s} | Area: {l} ({p}) | Page Link: {url}")
    pills = "".join(f'<button class="pill" data-i="{i}" aria-pressed="{str(i == 0).lower()}">{e(n)}: <s>{money(v)}</s> <b data-price="{v}">{money(max(0, v-d))}</b></button>' for i, (n, v) in enumerate(r["pk"]))
    table = "".join(f'<tr><td>{e(n)}</td><td>{money(v)}</td><td data-price="{v}">{money(max(0, v-d))}</td></tr>' for n, v in r["pk"])
    save = min(100, round(100 * min(d, low) / low))
    faq = "".join(f"<details><summary>{e(q)}</summary><p>{e(clip(a, 900))}</p></details>" for q, a in r["faqs"])
    body = f"""<p class="fresh">Today: <span id="today"></span>. Rates last updated: <time id="rates-updated" datetime="{e(data_date)}">{e(data_date)}</time>.</p>
<section class="box wide"><p class="mute"><a href="index.html">Home</a> / <a href="hub-{r['cslug']}.html">{e(c)}</a></p><h1>{e(h1)}</h1>
<h2>AI &amp; Local Rate Quick-Summary</h2><p class="summary">{e(clip(capsule, 600))}</p>
<a class="cta" data-tap1 href="{e(static)}">Tap 1: Instant WhatsApp Callback (Get <span data-off>₹{d}</span> OFF)</a>
<p class="mute">Code <span data-code>{e(CFG['promoCode'])}</span>. WhatsApp opens with your message ready; press send.</p></section>
<section class="box third"><h2>Choose a package</h2>{pills}<input id="nm" placeholder="Name (optional)" aria-label="Name" maxlength="60"><input id="lm" placeholder="Chowk or landmark (optional)" aria-label="Chowk or landmark" maxlength="100">
<button class="cta" id="send">Tap 2: Send Quote Details on WhatsApp</button></section>
<section class="box"><h2>Compare packages</h2><div class="scroll"><table><thead><tr><th>Package</th><th>Listed rate</th><th>With offer</th></tr></thead><tbody>{table}</tbody></table></div>
<p class="mute">Offer saves up to {save}% on the entry package.</p><div class="bar" aria-hidden="true"><i style="width:{save}%"></i></div></section>"""
    for head, txt in (("Cost breakdown", r["cost"]), ("Local market", r["market"])):
        if txt: body += f'<section class="box half"><h2>{head}</h2><p>{e(clip(txt, 2500))}</p></section>'
    if faq: body += f'<section class="box"><h2>Questions</h2>{faq}</section>'
    body += f"""<section class="box half"><h2>Related guides</h2>{links((x['slug'] + '.html', label(x)) for x in related)}</section>
<section class="box half"><h2>Own a {e(c)} business in {e(l)} ({e(p)})?</h2><p>Rent this page and receive customer leads on your WhatsApp.</p><a class="cta" id="rent" href="https://api.whatsapp.com/send?phone={CFG['vendorRentWhatsapp']}">Ask about renting this page</a></section>
<a class="cta sticky" data-tap1 href="{e(static)}">⚡ 1-Tap WhatsApp Quote in {e(l)} – <span data-off>₹{d}</span> OFF</a>
<script>window.PAGE={json.dumps({"s": s, "l": l, "p": p, "c": c, "k": r["pk"]}, ensure_ascii=False).replace("<", "\\u003c")}</script>"""
    area = {"@type": "Place", "name": f"{l}, Nayagarh, Odisha", "address": {"@type": "PostalAddress", "addressLocality": l, "addressRegion": "Odisha", "postalCode": p, "addressCountry": "IN"}}
    graph = [
      {"@type": "Service", "name": s, "serviceType": c, "areaServed": area,
       "hasOfferCatalog": {"@type": "OfferCatalog", "name": f"{s} packages", "itemListElement": [{"@type": "Offer", "name": n, "price": v, "priceCurrency": "INR"} for n, v in r["pk"]]}},
      {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate([("Home", BASE_URL + "/"), (c, f"{BASE_URL}/hub-{r['cslug']}.html"), (s, url)], 1)]},
      {"@type": "WebPage", "url": url, "name": h1, "speakable": {"@type": "SpeakableSpecification", "cssSelector": ["h1", ".summary"]}}]
    if r["faqs"]:
        graph.append({"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": clip(a, 900)}} for q, a in r["faqs"]]})
    out = shell(name, r["title"] or h1, r["desc"] or capsule, body, ld({"@context": "https://schema.org", "@graph": graph}))
    return name, out

def paged(prefix, title, rows, made, size=80):
    """Write listing pages of `size` links each; return the first file name."""
    total = (len(rows) + size - 1) // size
    for n in range(total):
        name = f"{prefix}-{n+1}.html"
        nav = [(f"{prefix}-{m+1}.html", f"Page {m+1}") for m in (n-1, n+1) if 0 <= m < total]
        body = f'<section class="box"><h1>{e(title)}, page {n+1} of {total}</h1>{links((r["slug"] + ".html", label(r)) for r in rows[n*size:(n+1)*size])}{links(nav)}</section>'
        write(name, shell(name, f"{title} - page {n+1}", f"{title}: local rate guides, page {n+1}.", body))
        made.append(name)
    return f"{prefix}-1.html"

def main():
    rows = load()
    shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
    data_date = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=5, minutes=30))).date().isoformat()
    write("config.js", "window.NYG=" + json.dumps(CFG, indent=2) + ";\n")
    write("app.js", JS); write("styles.css", CSS)
    cats, svcs, locs = defaultdict(list), defaultdict(list), defaultdict(list)
    for r in rows:
        cats[r["cslug"]].append(r); svcs[r["service"]].append(r); locs[r["locality"]].append(r)
    related = defaultdict(dict)
    for groups in (svcs, locs):
        for g in groups.values():
            for i, r in enumerate(g):
                added = 0
                for k in range(1, len(g)):
                    x = g[(i + k) % len(g)]
                    if x["slug"] not in related[r["slug"]]:
                        related[r["slug"]][x["slug"]] = x; added += 1
                    if added == 3: break
    made, big = [], 0
    for n, r in enumerate(rows, 1):
        rel = related[r["slug"]]
        for x in cats[r["cslug"]][:12] + rows[:12]:
            if len(rel) >= 6: break
            if x is not r: rel.setdefault(x["slug"], x)
        name, out = page(r, list(rel.values())[:6], data_date)
        big += len(out.encode()) >= 26 * 1024
        write(name, out); made.append(name)
        if n % 5000 == 0: print(f"  {n}/{len(rows)} pages")

    hubs, guides = [], []
    for slug, g in sorted(cats.items()):
        cat, name = g[0]["category"], f"hub-{slug}.html"
        first = paged(f"guides-{slug}", f"All {cat} guides", g, made)
        body = f'<section class="box"><h1>{e(cat)} rates in Nayagarh</h1>{links((r["slug"] + ".html", label(r)) for r in g[:60])}<a class="cta" href="{first}">Browse all {len(g):,} guides</a></section>'
        write(name, shell(name, f"{cat} rates in Nayagarh, Odisha", f"Compare {cat} package rates across Nayagarh localities.", body))
        made.append(name); hubs.append((name, cat, len(g))); guides.append((first, f"{cat} ({len(g):,})"))
    write("all-guides.html", shell("all-guides.html", "All Nayagarh service rate guides", "Every guide, grouped by category.",
          f'<section class="box"><h1>All guides by category</h1>{links(guides)}</section>'))
    towns = ""
    for t in TOWNS:
        g = [r for l, v in locs.items() if t.lower() in l.lower() for r in v]
        if g: towns += f'<li><a href="{paged("area-" + slugify(t), t + " service rates", g, made)}">{t}</a></li>'
    cards = "".join(f'<a class="box third" href="{h}" style="text-decoration:none"><h2>{e(c)}</h2><p class="mute">{n:,} guides</p></a>' for h, c, n in hubs)
    body = f"""<p class="fresh">Today: <span id="today"></span>. Rates last updated: <time id="rates-updated" datetime="{e(data_date)}">{e(data_date)}</time>.</p>
<section class="box wide"><h1>Nayagarh service rates and WhatsApp quotes</h1><p>{e(CFG['tagline'])}</p><label for="find">Find a service and locality</label><input id="find" type="search" placeholder="Try: electrician Odagaon" autocomplete="off"><ul id="hits" aria-live="polite"></ul></section>
<section class="box third"><h2>Towns</h2><ul>{towns}</ul></section>{cards}"""
    write("index.html", shell("index.html", CFG["brandName"], CFG["tagline"], body))
    made = ["index.html", "all-guides.html"] + made

    s_list, l_list = list(svcs), list(locs)
    si, li = {v: i for i, v in enumerate(s_list)}, {v: i for i, v in enumerate(l_list)}
    write("search-index.json", json.dumps({"s": s_list, "l": l_list, "r": [[si[r["service"]], li[r["locality"]], r["slug"]] for r in rows]}, ensure_ascii=False, separators=(",", ":")))

    txt = [f"# {CFG['brandName']}", "", f"> {len(rows):,} service and locality rate pages for Nayagarh, Odisha. Rates last updated {data_date}. Confirm final price with the provider.", "", "## Listed rate ranges by service"]
    for s, g in sorted(svcs.items()):
        v = [p for r in g for _, p in r["pk"]]
        txt.append(f"- [{s}]({BASE_URL}/{g[0]['slug']}.html): INR {min(v)}-{max(v)} across {len(g)} pages")
    write("llms.txt", "\n".join(txt + ["", "## Index", f"- [All guides]({BASE_URL}/all-guides.html)", f"- [Sitemap]({BASE_URL}/sitemap.xml)", ""]))

    head = '<?xml version="1.0" encoding="UTF-8"?>\n'; ns = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
    maps = []
    for i in range(0, len(made), 2500):
        name = f"sitemap-{len(maps)+1}.xml"
        urls = "".join(f"<url><loc>{e(BASE_URL + '/' + ('' if p == 'index.html' else p))}</loc></url>\n" for p in made[i:i+2500])
        write(name, f"{head}<urlset {ns}>\n{urls}</urlset>\n"); maps.append(name)
    write("sitemap.xml", head + f"<sitemapindex {ns}>\n" + "".join(f"<sitemap><loc>{BASE_URL}/{m}</loc></sitemap>\n" for m in maps) + "</sitemapindex>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\nSitemap: {BASE_URL}/sitemap.xml\nLLMs-Txt: {BASE_URL}/llms.txt\n")
    print(f"Done: {len(rows):,} service pages, {len(cats)} hubs, {len(maps)} sitemaps in {OUT}/")
    if big: print(f"WARNING: {big} pages are 26KB or larger.")

if __name__ == "__main__":
    main()


# GOOGLE_SEARCH_CONSOLE_INJECTION
from pathlib import Path as _GSCPath
import re as _GSCRe
_gsc_tag = '<meta name="google-site-verification" content="bNEd929pKWnv3eiyLRpK56n4W0SSEIggL_geAzB2jk4" />'
_gsc_count = 0
for _gsc_file in _GSCPath("dist").rglob("*.html"):
    _gsc_html = _gsc_file.read_text(encoding="utf-8")
    if "bNEd929pKWnv3eiyLRpK56n4W0SSEIggL_geAzB2jk4" not in _gsc_html:
        _gsc_html, _gsc_n = _GSCRe.subn(r"</head>", _gsc_tag + "</head>", _gsc_html, count=1, flags=_GSCRe.I)
        if _gsc_n:
            _gsc_file.write_text(_gsc_html, encoding="utf-8")
            _gsc_count += 1
print("Google verification added to", _gsc_count, "HTML pages")
