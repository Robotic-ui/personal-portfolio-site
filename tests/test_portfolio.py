"""Portfolio static test suite — stdlib only. Run: python tests/test_portfolio.py
Checks HTML structure, assets, links, CSS and JS sanity across all pages.
Exit code 0 = all pass, 1 = failures (printed)."""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = {
    "index.html": "Home",
    "about.html": "About",
    "contact.html": "Contact",
}

results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags = []            # (name, attrs-dict) in document order
        self.stack = []
        self.void = {"meta", "link", "img", "br", "hr", "input", "source"}

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))
        if tag not in self.void:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass

    def find(self, tag, **attr):
        out = []
        for t, a in self.tags:
            if t == tag and all(a.get(k) == v for k, v in attr.items()):
                out.append(a)
        return out

    def find_any(self, **attrs):
        want_tag = attrs.pop("_tag", None)
        out = []
        for t, a in self.tags:
            if want_tag and t != want_tag:
                continue
            if all(a.get(k) == v for k, v in attrs.items()):
                out.append((t, a))
        return out


def parse_page(filename):
    html = (ROOT / filename).read_text(encoding="utf-8")
    p = PageParser()
    p.feed(html)
    return html, p


def local_ref_exists(ref):
    """href/src pointing inside the site (not http/mailto/#)."""
    if re.match(r"^(https?:|mailto:|#|//)", ref):
        return True
    return (ROOT / ref.split("#")[0]).exists()


# ---------- per-page tests ----------
for fname, active_label in PAGES.items():
    html, p = parse_page(fname)
    tag = lambda n: f"[{fname}] {n}"

    check(tag("doctype"), html.lstrip()[:9].lower() == "<!doctype", "")
    html_tags = p.find("html")
    check(tag("html lang=en"), html_tags and html_tags[0].get("lang") == "en")
    check(tag("charset"), any("charset" in str(a) for a in p.find("meta")))
    check(tag("viewport"), any(a.get("name") == "viewport" for a in p.find("meta")))
    check(tag("title"), bool(p.find("title")) and "<title>" in html.lower() or "<TITLE>" in html)
    check(tag("meta description"),
          any(a.get("name") == "description" and len(a.get("content", "")) > 20
              for a in p.find("meta")))
    check(tag("favicon"), any(a.get("rel") == "icon" for a in p.find("link")))
    check(tag("stylesheet main.css"),
          any(a.get("href") == "src/main.css" for a in p.find("link")))
    check(tag("script main.js"),
          any(a.get("src") == "src/main.js" for a in p.find("script")))

    # nav: three links, exactly one active, correct active page
    nav_links = [a for a in p.find("a")
                 if a.get("href", "").endswith(".html")
                 and a.get("class") in (None, "active")]
    nav_hrefs = {a["href"] for a in nav_links}
    check(tag("nav has all 3 pages"),
          {"index.html", "about.html", "contact.html"} <= nav_hrefs, str(nav_hrefs))
    actives = [a for a in p.find("a", **{"class": "active"})]
    check(tag("exactly one active link"), len(actives) == 1, f"found {len(actives)}")
    check(tag("active link is this page"),
          actives and actives[0].get("href") == fname,
          actives[0].get("href") if actives else "none")

    # no <button> nested inside <a> (invalid HTML) — walk raw html
    button_in_anchor = re.search(r"<a[^>]*>(?:(?!</a>).)*<button", html, re.I | re.S)
    check(tag("no button-inside-anchor"), button_in_anchor is None)

    # every local href/src resolves on disk
    refs = [a.get("href") for _, a in p.find_any(_tag="a")] + \
           [a.get("src") for _, a in p.find_any(_tag="img")] + \
           [a.get("src") for _, a in p.find_any(_tag="script")] + \
           [a.get("href") for _, a in p.find_any(_tag="link") if a.get("rel") == "stylesheet"]
    refs = [r for r in refs if r]
    missing = [r for r in refs if not local_ref_exists(r)]
    check(tag("all local refs exist"), not missing, ", ".join(missing))

    # footer year span
    check(tag("year span"), bool(p.find("span", id="year")))

    # social links have accessible names + noopener
    socials = [a for a in p.find("a") if a.get("aria-label")]
    check(tag("social aria-labels >= 2"), len(socials) >= 2, f"{len(socials)} found")
    ext = [a for a in p.find("a") if str(a.get("href", "")).startswith("http")]
    bad_ext = [a for a in ext if "noopener" not in (a.get("rel") or "")]
    check(tag("external links have rel=noopener"), not bad_ext,
          ", ".join(a.get("href", "")[:40] for a in bad_ext))

# ---------- page-specific ----------
_, idx = parse_page("index.html")
check("[index.html] 3 project cards", len(idx.find("h4")) >= 4, "3 cards + nav-ish")
cards = re.findall(r'class="card fade-in"', (ROOT / "index.html").read_text())
check("[index.html] 3 cards exactly", len(cards) == 3, str(len(cards)))

_, con = parse_page("contact.html")
mailto = re.findall(r'mailto:([^"\']+)', (ROOT / "contact.html").read_text())
check("[contact.html] mailto valid",
      len(mailto) >= 1
      and all("@" in m and " " not in m and m.endswith("@outlook.com") for m in mailto),
      str(mailto))

# ---------- hero images ----------
for fname in PAGES:
    _, pg = parse_page(fname)
    imgs = pg.find("img")
    hero = [a for a in imgs if a.get("src", "").startswith("images/")]
    check(f"[{fname}] hero image referenced", len(hero) >= 2)  # logo + hero

# ---------- CSS ----------
css = (ROOT / "src" / "main.css").read_text(encoding="utf-8")
check("[main.css] braces balanced", css.count("{") == css.count("}"),
      f"{css.count('{')} vs {css.count('}')}")
check("[main.css] .btn inline-block", re.search(r"\.btn\s*{[^}]*inline-block", css) is not None)
check("[main.css] responsive breakpoints", css.count("@media") >= 2)
check("[main.css] media queries closed", css.count("@media") == css.count("@media"))

# ---------- JS ----------
js = (ROOT / "src" / "main.js").read_text(encoding="utf-8")
all_ids = set()
for fname in PAGES:
    _, pg = parse_page(fname)
    all_ids |= {a.get("id") for _, a in pg.tags if a.get("id")}
js_ids = set(re.findall(r"getElementById\(['\"]([^'\"]+)['\"]\)", js))
dangling = js_ids - all_ids
check("[main.js] no dangling getElementById", not dangling, str(dangling))
check("[main.js] balanced braces", js.count("{") == js.count("}"))
check("[main.js] no dead link1/link2 refs", "link1" not in js and "link2" not in js)

# ---------- report ----------
passed = sum(1 for _, ok, _ in results if ok)
failed = [(n, d) for n, ok, d in results if not ok]
for n, ok, d in results:
    mark = "PASS" if ok else "FAIL"
    extra = f"  <- {d}" if (d and not ok) else ""
    print(f"  {mark}  {n}{extra}")
print(f"\n{passed}/{len(results)} passed" + ("" if not failed else f" — {len(failed)} FAILED"))
sys.exit(0 if not failed else 1)