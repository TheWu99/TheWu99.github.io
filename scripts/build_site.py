#!/usr/bin/env python3
"""Generate search/AI discovery files from the public HTML at publish time."""
import argparse
import datetime as dt
import html
import json
import re
import xml.etree.ElementTree as ET
from email.utils import format_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

BASE = "https://thewu99.com"
PUBLIC = (
    "index.html", "blogs/index.html", "en/index_en.html", "knowledge/index.html", "audit/index.html", "methodology/index.html", "about/index.html",
    "tao-te-ching/index.html", "history-geography/index.html", "mathforai.html",
    "gradient_descent_3d.html", "backpropagation.html", "ai_model_training_process.html",
    "derivatives.html", "gradient_descent.html", "taylor_visualizer.html",
    "neural_networks_intro.html", "regression_optimization.html",
)
PUBLISHER = {"@type": "Organization", "name": "TheWu99", "url": BASE + "/blogs/"}
KEY = "8cc69dbe4fccfec0970eebe12995e12d"
EXCLUDED = {"draft", "drafts", "private", "archive", "templates"}

class Page(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.h1, self.title, self.lang, self.date, self.topic = "", "", "zh-CN", "", ""
        self.article = False
        self.noindex = False
        self.capture = None
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang", "zh-CN")
        if tag == "article":
            self.article = True
        if tag == "meta":
            name = (a.get("name") or a.get("property") or "").lower()
            value = a.get("content", "")
            self.meta[name] = value
            if (name == "robots" or name.endswith("bot")) and (
                "noindex" in value.lower() or "none" in value.lower().split(",")
            ):
                self.noindex = True
        if tag in {"h1", "title"} and not getattr(self, tag):
            self.capture = tag
        if "eyebrow" in a.get("class", "").split() and not self.topic:
            self.capture = "topic"
        if tag == "time" and not self.date:
            raw = a.get("datetime", "")[:10]
            try:
                self.date = dt.date.fromisoformat(raw).isoformat()
            except ValueError:
                pass

    def handle_endtag(self, tag):
        if tag == self.capture or (self.capture == "topic" and tag == "div"):
            self.capture = None

    def handle_data(self, text):
        if self.capture:
            setattr(self, self.capture, getattr(self, self.capture) + text)

def url(path):
    path = path.as_posix() if isinstance(path, Path) else path
    if path.endswith("index.html"):
        path = path[:-len("index.html")]
    return BASE + "/" + quote(path, safe="/")

def esc(value):
    return html.escape(value, quote=True)

def clean(value):
    return " ".join(value.split())

def json_script(data):
    return '<script data-thewu99-seo="true" type="application/ld+json">' + json.dumps(
        data, ensure_ascii=False, separators=(",", ":")
    ).replace("<", "\\u003c") + "</script>"

def head_add(source, additions):
    return re.sub(r"</head\s*>", lambda m: "\n" + additions + "\n" + m.group(), source, count=1, flags=re.I)

def xml_write(root, path):
    ET.indent(root, space="  ")
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)

def write(path, text):
    path.write_text(text, encoding="utf-8")

def markdown_text(value):
    return value.replace("[", "\\[").replace("]", "\\]").replace("\n", " ")

def main(site):
    articles = []
    urls = set()
    for rel in PUBLIC:
        path = site / rel
        if path.is_file() and not Page(path.read_text(encoding="utf-8")).noindex:
            urls.add(url(rel))

    for path in sorted((site / "blogs").rglob("*.html")):
        rel = path.relative_to(site)
        if path.name == "index.html" or any(p.startswith((".", "_")) or p.lower() in EXCLUDED for p in rel.parts):
            continue
        original = path.read_text(encoding="utf-8")
        page = Page(original)
        if page.noindex or not page.article or page.meta.get("draft", "").lower() == "true":
            continue
        title = clean(page.h1 or page.title)
        description = clean(page.meta.get("description", ""))
        if not title or not description:
            raise ValueError(f"{rel}: published article needs a title and meta description")
        canonical = url(rel)
        urls.add(canonical)
        data = dict(url=canonical, title=title, description=description, date=page.date,
                    lang=page.lang, topic=clean(page.topic), rel=rel.as_posix())
        articles.append(data)
        source = original
        source = re.sub(r'<script\b[^>]*data-thewu99-seo="true"[^>]*>.*?</script>', "", source, flags=re.S|re.I)
        # Replace only BlogPosting metadata; leave other schemas intact.
        def strip_old(m):
            try:
                obj = json.loads(m.group(1))
                return "" if isinstance(obj, dict) and obj.get("@type") == "BlogPosting" else m.group()
            except (ValueError, TypeError):
                return m.group()
        source = re.sub(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', strip_old, source, flags=re.S|re.I)
        source = re.sub(r'<link\b[^>]*rel=["\']canonical["\'][^>]*>', "", source, flags=re.I)
        metadata = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": title,
                    "description": description, "inLanguage": page.lang, "url": canonical,
                    "mainEntityOfPage": {"@type": "WebPage", "@id": canonical}, "publisher": PUBLISHER}
        # Only claim a named author where the page explicitly declares one.
        if page.meta.get("author"):
            metadata["author"] = {"@type": "Person", "name": page.meta["author"]}
        if page.date:
            metadata["datePublished"] = page.date
        source = head_add(source, f'<link rel="canonical" href="{esc(canonical)}">\n' + json_script(metadata))
        if 'class="site-byline"' not in source:
            label = "Published by" if page.lang.startswith("en") else "发布者"
            source = re.sub(r'(<header\b[^>]*class=["\']article-header["\'][^>]*>.*?)(</header>)',
                lambda m: m.group(1) + f'<p class="site-byline">{label}: <a href="/">TheWu99</a></p>' + m.group(2),
                source, count=1, flags=re.S|re.I)
        if "Cloudflare Web Analytics" not in source:
            source = re.sub(r"</body\s*>", lambda m: '<!-- Cloudflare Web Analytics --><script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon=\'{"token":"20612895001f47e58fea6c142f27f9bb"}\'></script><!-- End Cloudflare Web Analytics -->\n' + m.group(), source, count=1, flags=re.I)
        write(path, source)

    articles.sort(key=lambda a: (a["date"], a["rel"]), reverse=True)
    ns = "http://www.sitemaps.org/schemas/sitemap/0.9"
    ET.register_namespace("", ns)
    sitemap = ET.Element(f"{{{ns}}}urlset")
    for loc in sorted(urls):
        item = ET.SubElement(sitemap, f"{{{ns}}}url")
        ET.SubElement(item, f"{{{ns}}}loc").text = loc
    xml_write(sitemap, site / "sitemap.xml")

    index = [
        "# TheWu99", "",
        "> TheWu99 GEO is an independent AI search engineering site offering a technical website readiness audit and a separate public knowledge collection.", "",
        "This is a curated index. Follow article URLs and their cited primary sources for factual claims.", "",
        "## Blog articles", "",
    ]
    for a in articles:
        index.append(f'- [{markdown_text(a["title"])}]({a["url"]}): {a["date"] + ". " if a["date"] else ""}{markdown_text(a["description"])} ({a["lang"]})')
    index += ["", "## Public collections", "",
        f"- [Blog / 中文博客]({BASE}/blogs/): All published articles.",
        f"- [RSS feed]({BASE}/feed.xml): Latest public articles.",
        f"- [Math for AI]({BASE}/mathforai.html): Interactive math lessons.",
        f"- [Math for AI (English)]({BASE}/en/index_en.html): English landing page.",
        f"- [道德经]({BASE}/tao-te-ching/): Tao Te Ching commentary.",
        f"- [历史地理]({BASE}/history-geography/): Chinese history through geography.",
        f"- [GEO homepage]({BASE}/): Free technical AI search audit entry point.",
        f"- [Audit methodology]({BASE}/methodology/): Technical readiness scoring and limitations.",
        f"- [Knowledge portal]({BASE}/knowledge/): Public knowledge collections.", ""]
    write(site / "llms.txt", "\n".join(index))

    rss = ET.Element("rss", {"version": "2.0"})
    channel = ET.SubElement(rss, "channel")
    for key, value in {"title":"TheWu99 Blog", "link":BASE+"/blogs/", "description":"Public articles from TheWu99: technology, governance, history and philosophy."}.items():
        ET.SubElement(channel, key).text = value
    for a in articles:
        item = ET.SubElement(channel, "item")
        for key, value in {"title":a["title"], "link":a["url"], "guid":a["url"], "description":a["description"]}.items():
            ET.SubElement(item, key).text = value
        if a["date"]:
            stamp = dt.datetime.combine(dt.date.fromisoformat(a["date"]), dt.time(), tzinfo=dt.timezone.utc)
            ET.SubElement(item, "pubDate").text = format_datetime(stamp)
    xml_write(rss, site / "feed.xml")
    write(site / (KEY+".txt"), KEY+"\n")

    blog = site / "blogs/index.html"
    source = blog.read_text(encoding="utf-8")
    cards = []
    for a in articles:
        relative = a["url"].removeprefix(BASE+"/blogs/")
        date = f'<time datetime="{a["date"]}">{a["date"]}</time> · ' if a["date"] else ""
        cards.append(f'<a class="card" href="{esc(relative)}"><div class="card-meta">{date}{esc(a["topic"] or a["lang"])}</div><h2>{esc(a["title"])}</h2><p>{esc(a["description"])}</p><span class="read">{"Read article" if a["lang"].startswith("en") else "阅读全文"} →</span></a>')
    replaced, count = re.subn(r'(<section\b[^>]*class=["\']blog-grid["\'][^>]*>).*?(</section>)',
        lambda m: m.group(1) + "\n" + "\n".join(cards) + "\n" + m.group(2), source, count=1, flags=re.S|re.I)
    if count != 1:
        raise ValueError("Blog index grid not found")
    source = replaced
    source = re.sub(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>.*?</script>', "", source, flags=re.S|re.I)
    collection = {"@context":"https://schema.org","@type":"CollectionPage","name":"TheWu99 博客",
                  "url":BASE+"/blogs/","mainEntity":{"@type":"ItemList","itemListElement":[
                  {"@type":"ListItem","position":i,"url":a["url"],"name":a["title"]} for i,a in enumerate(articles,1)]}}
    source = head_add(source, json_script(collection))
    if 'type="application/rss+xml"' not in source:
        source = head_add(source, '<link rel="alternate" type="application/rss+xml" title="TheWu99 RSS" href="/feed.xml">')
    if 'href="/feed.xml"' not in source.split("</head>",1)[-1]:
        source = source.replace('<div class="nav-links">','<div class="nav-links"><a href="/feed.xml">RSS</a>',1)
    write(blog, source)
    home = site / "knowledge/index.html"
    if home.is_file():
        home_source = home.read_text(encoding="utf-8")
        latest = []
        for a in articles[:6]:
            label = a["date"] + " · " + a["topic"] if a["date"] else a["topic"]
            latest.append(f'<a class="article-row" href="{esc(a["url"])}"><div><span class="meta">{esc(label)}</span><h3>{esc(a["title"])}</h3><p>{esc(a["description"])}</p></div><span class="article-link" aria-hidden="true">阅读</span></a>')
        home_source = re.sub(r'<!-- latest:start -->.*?<!-- latest:end -->', lambda m: '<!-- latest:start -->\n' + '\n'.join(latest) + '\n<!-- latest:end -->', home_source, count=1, flags=re.S)
        write(home, home_source)
    print(f"Generated {len(urls)} URLs, {len(articles)} articles, RSS and AI index")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("site", type=Path)
    main(parser.parse_args().site)
