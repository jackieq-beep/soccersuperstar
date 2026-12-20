#!/usr/bin/env python3
"""Give every news post on simface.com its own page, in all 8 languages.

    python3 _tools/build_news.py

The posts on the English home page (the <article class="news-card"> blocks inside <section id="news">)
are the only thing you edit. This script reads them and writes:

* /news/<slug>/            one page per post (NewsArticle + Event structured data, dated, shareable)
* /news/                   the list of all posts
* /<lang>/news/...         the same pages in every language, using the _i18n tables
* the news block in sitemap.xml (between the <!-- news:start --> and <!-- news:end --> markers)

The slug comes from the post's image file name (soccer-superstar-news-<slug>.webp), so it is stable
even if the headline is edited later. build_languages.py runs this script for you.
"""
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_languages import LANGS, SITE, Translator, translate_body  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ORG_ID = SITE + "/#organization"
SHARE_IMAGE = SITE + "/assets/images/soccer-superstar-share.jpg"
LANG_CODES = {"en": ("", "en", "en_US", "EN", "en_US", False), **LANGS}
HREFLANG = {"en": "en", **{c: v[1] for c, v in LANGS.items()}}

# ── read the posts off the home page ──────────────────────────────────────────

ARTICLE = re.compile(r'<article class="news-card[^"]*" data-ends="(\d{4}-\d{2}-\d{2})">(.*?)</article>', re.S)


def attr(tag, name):
    m = re.search(r'\b' + name + r'="([^"]*)"', tag)
    return html.unescape(m.group(1)) if m else ""


def text(frag):
    return html.unescape(re.sub(r"<[^>]+>", "", frag)).strip()


def load_posts(src):
    posts = []
    for ends, body in ARTICLE.findall(src):
        img = re.search(r"<img[^>]*>", body).group(0)
        src_path = attr(img, "src")
        slug = re.sub(r"^.*soccer-superstar-news-|\.\w+$", "", src_path)
        posted = re.search(r'<time class="news-date" datetime="(\d{4}-\d{2}-\d{2})">(.*?)</time>', body)
        paras = re.findall(r"<p>(.*?)</p>", body, re.S)
        when = re.search(r'<p class="news-when">(.*?)</p>', body, re.S)
        posts.append({
            "slug": slug,
            "ends": ends,
            "image": src_path, "alt": attr(img, "alt"), "width": attr(img, "width"), "height": attr(img, "height"),
            "badge": text(re.search(r'<span class="news-badge">(.*?)</span>', body, re.S).group(1)),
            "tag": text(re.search(r'<p class="news-tag">(.*?)</p>', body, re.S).group(1)),
            "date": posted.group(1), "date_label": text(posted.group(2)),
            "title": text(re.search(r"<h3>(.*?)</h3>", body, re.S).group(1)),
            "paras": [p.strip() for p in paras],
            "when": when.group(1).strip() if when else "",
        })
    return posts


# ── shared page furniture (taken from the home page so it always matches) ─────

def furniture(src, prefix):
    """Header, footer and script of the home page, with section links made absolute."""
    head_start = src.index('    <header class="topbar">')
    head_end = src.index("    </header>") + len("    </header>\n")
    foot_start = src.index('    <footer class="footer">')
    foot_end = src.index("    </footer>") + len("    </footer>\n")
    cookie = src[src.index("  <!-- ═══ COOKIE NOTICE"):src.index("  <!-- ═══ PRIVACY POLICY MODAL")]
    script = src[src.rindex("  <script>"):src.rindex("  </script>") + len("  </script>\n")]
    home = prefix + "/"

    def absolute(s):
        s = s.replace('href="#home"', f'href="{home}"').replace('href="#news"', f'href="{prefix}/news/"')
        return re.sub(r'href="#(features|modes|gallery|faq|contact|play|social)"', lambda m: f'href="{home}#{m.group(1)}"', s)
    return absolute(src[head_start:head_end]), absolute(src[foot_start:foot_end]), cookie, script


def set_lang_picker(page, code, path):
    """Point every language in the picker at the same page in that language, and mark the current one."""
    for c, v in LANG_CODES.items():
        folder = "" if c == "en" else "/" + v[0]
        page = page.replace(f'href="{"/" if c == "en" else "/" + v[0] + "/"}" hreflang="{HREFLANG[c]}"',
                            f'href="{folder}{path}" hreflang="{HREFLANG[c]}"', 1)
    page = page.replace(' data-lang="en" aria-current="true"', ' data-lang="en"')
    page = page.replace(f' data-lang="{code}">', f' data-lang="{code}" aria-current="true">', 1)
    if code != "en":
        page = page.replace('<span class="lang-current">EN</span>', f'<span class="lang-current">{LANG_CODES[code][3]}</span>', 1)
    return page


# ── page templates ─────────────────────────────────────────────────────────────

def head(code, path, title, desc, og_type, image, image_alt, ld, extra_meta=""):
    folder, lang, locale, *_ , rtl = LANG_CODES[code]
    url = f"{SITE}{'' if code == 'en' else '/' + folder}{path}"
    alts = "".join(f'  <link rel="alternate" hreflang="{HREFLANG[c]}" href="{SITE}{"" if c == "en" else "/" + v[0]}{path}">\n'
                   for c, v in LANG_CODES.items())
    alts += f'  <link rel="alternate" hreflang="x-default" href="{SITE}{path}">\n'
    og_alt = "".join(f'  <meta property="og:locale:alternate" content="{v[2]}">\n' for c, v in LANG_CODES.items() if c != code)
    return f'''<!DOCTYPE html>
<html lang="{lang}"{' dir="rtl"' if rtl else ""}>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title, quote=False)}</title>
  <meta name="description" content="{html.escape(desc)}">
  <meta name="author" content="Real Freestyle Soccer">
  <meta name="robots" content="index, follow, max-image-preview:large">
  <link rel="canonical" href="{url}">
{alts}
  <meta property="og:type" content="{og_type}">
  <meta property="og:site_name" content="Soccer Superstar">
  <meta property="og:title" content="{html.escape(title)}">
  <meta property="og:description" content="{html.escape(desc)}">
  <meta property="og:image" content="{image}">
  <meta property="og:image:alt" content="{html.escape(image_alt)}">
  <meta property="og:url" content="{url}">
  <meta property="og:locale" content="{locale}">
{og_alt}{extra_meta}  <meta name="twitter:card" content="summary_large_image">
  <meta name="twitter:title" content="{html.escape(title)}">
  <meta name="twitter:description" content="{html.escape(desc)}">
  <meta name="twitter:image" content="{image}">
  <meta name="twitter:image:alt" content="{html.escape(image_alt)}">

  <link rel="icon" type="image/svg+xml" href="/assets/icons/favicon.svg">
  <link rel="icon" type="image/png" sizes="32x32" href="/assets/icons/favicon-32.png">
  <link rel="apple-touch-icon" href="/assets/icons/apple-touch-icon.png">
  <link rel="manifest" href="/site.webmanifest">
  <meta name="theme-color" content="#05070c">
  <link rel="preload" href="/assets/fonts/unbounded-variable.woff" as="font" type="font/woff" crossorigin>
  <link rel="stylesheet" href="/styles.css">

  <script type="application/ld+json">
  {ld}
  </script>
</head>
'''


def ld_json(data):
    return json.dumps(data, ensure_ascii=False, indent=2).replace("\n", "\n  ")


def card(p, prefix, lazy=True):
    """A news card with links, as used on the list page and under each post."""
    return f'''          <article class="news-card frame-cut" data-ends="{p["ends"]}">
            <a class="news-media" href="{prefix}/news/{p["slug"]}/" tabindex="-1" aria-hidden="true">
              <img src="{p["image"]}" alt="{html.escape(p["alt"])}" width="{p["width"]}" height="{p["height"]}"{' loading="lazy"' if lazy else ""}>
              <span class="news-badge">{p["badge"]}</span>
            </a>
            <div class="news-copy">
              <div class="news-meta"><p class="news-tag">{p["tag"]}</p><time class="news-date" datetime="{p["date"]}">{p["date_label"]}</time></div>
              <h3><a href="{prefix}/news/{p["slug"]}/">{p["title"]}</a></h3>
              <p>{p["paras"][0]}</p>
              {"<p class=\"news-when\">" + p["when"] + "</p>" if p["when"] else ""}
              <a class="news-more" href="{prefix}/news/{p["slug"]}/">Read more</a>
            </div>
          </article>
'''


def iso_range(when_text, ends, posted):
    """Event start/end for structured data: the end date is on the card; the start is the posted date."""
    return posted, ends


def post_page(p, posts, code, parts):
    prefix = "" if code == "en" else "/" + LANG_CODES[code][0]
    path = f"/news/{p['slug']}/"
    url = f"{SITE}{prefix}{path}"
    header, footer, cookie, script = parts
    desc = text(p["paras"][0])
    image = SITE + p["image"]
    start, end = iso_range(p["when"], p["ends"], p["date"])
    ld = ld_json({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "NewsArticle", "@id": url + "#article", "headline": p["title"], "description": desc,
             "datePublished": p["date"], "dateModified": p["date"], "image": [image],
             "mainEntityOfPage": url, "url": url, "inLanguage": HREFLANG[code], "articleSection": "News",
             "about": {"@id": SITE + "/#soccer-superstar"},
             "author": {"@id": ORG_ID}, "publisher": {"@id": ORG_ID},
             "isPartOf": {"@id": SITE + "/#website"}},
            {"@type": "Event", "@id": url + "#event", "name": p["title"], "description": desc,
             "startDate": start, "endDate": end, "image": image, "url": url,
             "eventAttendanceMode": "https://schema.org/OnlineEventAttendanceMode",
             "eventStatus": "https://schema.org/EventScheduled",
             "location": {"@type": "VirtualLocation", "url": SITE + "/"},
             "organizer": {"@id": ORG_ID},
             "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD", "availability": "https://schema.org/InStock", "url": SITE + "/#play"},
             "performer": {"@type": "Organization", "@id": ORG_ID},
             "workFeatured": {"@id": SITE + "/#soccer-superstar"}},
            {"@type": "Organization", "@id": ORG_ID, "name": "Real Freestyle Soccer", "url": SITE + "/",
             "logo": SITE + "/assets/icons/icon-512.png"},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}{prefix}/"},
                {"@type": "ListItem", "position": 2, "name": "News", "item": f"{SITE}{prefix}/news/"},
                {"@type": "ListItem", "position": 3, "name": p["title"], "item": url}]},
        ]})
    extra = f'  <meta property="article:published_time" content="{p["date"]}T00:00:00+00:00">\n  <meta property="article:section" content="News">\n'
    others = [q for q in posts if q["slug"] != p["slug"]][:3]
    body = f'''<body>
  <div class="site-shell">
{header}
    <div class="pitch-bg" aria-hidden="true"></div>

    <main id="post">
      <article class="post section" data-ends="{p["ends"]}">
        <nav class="breadcrumb" aria-label="Breadcrumb">
          <a href="{prefix}/">Home</a><span aria-hidden="true">/</span><a href="{prefix}/news/">News</a>
        </nav>
        <div class="news-meta"><p class="news-tag">{p["tag"]}</p><time class="news-date" datetime="{p["date"]}">{p["date_label"]}</time></div>
        <h1>{p["title"]}</h1>
        {"<p class=\"news-when\">" + p["when"] + "</p>" if p["when"] else ""}
        <figure class="post-hero frame-cut">
          <img src="{p["image"]}" alt="{html.escape(p["alt"])}" width="{p["width"]}" height="{p["height"]}" fetchpriority="high">
        </figure>
        <div class="post-body">
          {"".join(f"<p>{x}</p>" for x in p["paras"])}
        </div>
        <div class="post-actions">
          <a href="{prefix}/#play" class="button button-primary">Play Now</a>
          <a href="{prefix}/news/" class="button button-secondary">All news</a>
        </div>
      </article>

      <section class="news section post-more" id="news" data-ended-label="Event ended">
        <div class="section-heading">
          <h2>More news</h2>
        </div>
        <div class="news-grid">
{"".join(card(q, prefix) for q in others)}        </div>
      </section>
    </main>

{footer}  </div>

{cookie}{script}</body>
</html>
'''
    return head(code, path, f'{p["title"]} | Soccer Superstar', desc, "article", image, p["alt"], ld, extra) + body


def list_page(posts, code, parts):
    prefix = "" if code == "en" else "/" + LANG_CODES[code][0]
    path = "/news/"
    url = f"{SITE}{prefix}{path}"
    header, footer, cookie, script = parts
    title = "News | Soccer Superstar"
    desc = "Soccer Superstar news: in-game events, new modes and updates, with the dates of every event."
    ld = ld_json({
        "@context": "https://schema.org",
        "@graph": [
            {"@type": "CollectionPage", "@id": url, "url": url, "name": title, "description": desc,
             "inLanguage": HREFLANG[code], "isPartOf": {"@id": SITE + "/#website"},
             "about": {"@id": SITE + "/#soccer-superstar"},
             "mainEntity": {"@type": "ItemList", "itemListElement": [
                 {"@type": "ListItem", "position": i + 1, "url": f"{SITE}{prefix}/news/{p['slug']}/", "name": p["title"]}
                 for i, p in enumerate(posts)]}},
            {"@type": "BreadcrumbList", "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": f"{SITE}{prefix}/"},
                {"@type": "ListItem", "position": 2, "name": "News", "item": url}]},
        ]})
    body = f'''<body>
  <div class="site-shell">
{header}
    <div class="pitch-bg" aria-hidden="true"></div>

    <main id="news-list">
      <section class="news section" id="news" data-ended-label="Event ended">
        <nav class="breadcrumb" aria-label="Breadcrumb">
          <a href="{prefix}/">Home</a><span aria-hidden="true">/</span><span>News</span>
        </nav>
        <div class="section-heading">
          <h1>News</h1>
          <p>In-game events, new modes and updates, with the dates of every event.</p>
        </div>
        <div class="news-grid">
{"".join(card(p, prefix, lazy=i > 0) for i, p in enumerate(posts))}        </div>
      </section>
    </main>

{footer}  </div>

{cookie}{script}</body>
</html>
'''
    return head(code, path, title, desc, "website", SHARE_IMAGE,
                "Soccer Superstar player lining up a free kick against a defensive wall in a packed stadium", ld) + body


# ── translation ────────────────────────────────────────────────────────────────

LD_FIELDS = {"headline", "description", "name"}
TITLE = re.compile(r"(<title>)(.*?)(</title>)", re.S)
META = re.compile(r'(<meta\s+(?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description|og:image:alt|twitter:image:alt)"\s+content=")([^"]*)(")')
LDJSON = re.compile(r'(<script type="application/ld\+json">)(.*?)(</script>)', re.S)


SUFFIX = " | Soccer Superstar"
DESC_META = ('description"', 'og:description"', 'twitter:description"')


def shorten(s, limit=160):
    """Meta descriptions: whole sentences up to the limit, else a clean cut with an ellipsis."""
    if len(s) <= limit:
        return s
    best = ""
    for m in re.finditer(r"[.!?。！？](?=\s|$)", s):
        if m.end() <= limit:
            best = s[: m.end()]
    if len(best) >= limit // 2:
        return best
    return s[: limit - 1].rsplit(" ", 1)[0] + "…"


def translate_page(page, t):
    def tr(s):  # "Headline | Soccer Superstar": translate the headline, keep the site name
        s = html.unescape(s)
        if s.endswith(SUFFIX):
            return (t(s[: -len(SUFFIX)]) or s[: -len(SUFFIX)]) + SUFFIX
        return t(s) or s

    def meta(m):
        v = tr(m.group(2))
        if m.group(1).split("=")[1].strip().startswith(DESC_META) or any(d in m.group(1) for d in DESC_META):
            v = shorten(v)
        return m.group(1) + html.escape(v, quote=True) + m.group(3)
    page = TITLE.sub(lambda m: m.group(1) + html.escape(tr(m.group(2)), quote=False) + m.group(3), page, 1)
    page = META.sub(meta, page)

    def ld(m):
        data = json.loads(m.group(2))

        def walk(node):
            if isinstance(node, dict):
                for k, v in node.items():
                    if isinstance(v, str) and k in LD_FIELDS:
                        node[k] = shorten(tr(v)) if k == "description" else tr(v)
                    else:
                        walk(v)
            elif isinstance(node, list):
                for x in node:
                    walk(x)
        walk(data)
        return m.group(1) + "\n  " + ld_json(data) + "\n  " + m.group(3)
    page = LDJSON.sub(ld, page, 1)
    start, end = page.index("<body>"), page.rindex("<script>")
    return page[:start] + translate_body(page[start:end], t) + page[end:]


# ── sitemap ────────────────────────────────────────────────────────────────────

def sitemap_block(posts):
    def entry(path, lastmod, freq, prio):
        alts = "".join(f'    <xhtml:link rel="alternate" hreflang="{HREFLANG[c]}" href="{SITE}{"" if c == "en" else "/" + v[0]}{path}"/>\n'
                       for c, v in LANG_CODES.items())
        out = ""
        for c, v in LANG_CODES.items():
            out += (f"  <url>\n    <loc>{SITE}{'' if c == 'en' else '/' + v[0]}{path}</loc>\n    <lastmod>{lastmod}</lastmod>\n"
                    f"    <changefreq>{freq}</changefreq>\n    <priority>{prio}</priority>\n{alts}  </url>\n")
        return out
    latest = max(p["date"] for p in posts) if posts else date.today().isoformat()
    block = entry("/news/", latest, "weekly", "0.8")
    for p in posts:
        block += entry(f"/news/{p['slug']}/", p["date"], "monthly", "0.6")
    return block


def update_sitemap(posts):
    path = ROOT / "sitemap.xml"
    xml = path.read_text(encoding="utf-8")
    block = "  <!-- news:start (written by _tools/build_news.py) -->\n" + sitemap_block(posts) + "  <!-- news:end -->\n"
    if "<!-- news:start" in xml:
        xml = re.sub(r"  <!-- news:start.*?<!-- news:end -->\n", block, xml, flags=re.S)
    else:
        xml = xml.replace("</urlset>", block + "</urlset>")
    latest = max(p["date"] for p in posts)
    xml = re.sub(r"(<loc>" + re.escape(SITE) + r"/</loc>\s*<lastmod>)[^<]*", lambda m: m.group(1) + latest, xml, 1)
    path.write_text(xml, encoding="utf-8")


# ── main ───────────────────────────────────────────────────────────────────────

def main():
    src = (ROOT / "index.html").read_text(encoding="utf-8")
    posts = load_posts(src)
    if not posts:
        sys.exit("No news posts found on index.html")
    missing_total, seen = 0, {}
    for code in LANG_CODES:
        prefix = "" if code == "en" else "/" + LANG_CODES[code][0]
        parts = furniture(src, prefix)
        table = {}
        if code != "en":
            p = ROOT / "_i18n" / f"{code}.json"
            table = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        t = Translator(table)
        pages = {"/news/index.html": list_page(posts, code, parts)}
        for p in posts:
            pages[f"/news/{p['slug']}/index.html"] = post_page(p, posts, code, parts)
        for rel, page in pages.items():
            page = translate_page(page, t if code != "en" else (lambda s: None))
            page = set_lang_picker(page, code, rel[: -len("index.html")])
            dest = ROOT / (prefix.strip("/") + rel if prefix else rel.lstrip("/"))
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(page, encoding="utf-8")
        seen[code] = set(t.seen)
        status = "ok" if not t.missing else f"{len(t.missing)} missing"
        print(f"news {code:6} {status:12} -> {len(pages)} pages")
        for s in t.missing:
            missing_total += 1
            print(f"         missing: {s[:90]}")
    update_sitemap(posts)
    print(f"sitemap.xml: {len(posts)} posts x {len(LANG_CODES)} languages")
    return missing_total, seen


if __name__ == "__main__":
    sys.exit(1 if main()[0] else 0)
