"""Portfolio static test suite — stdlib only. Run: python tests/test_portfolio.py

Validates the consolidated site architecture:
  - index.html  -> self-contained aurora homepage (no src/main.css, no theme
                   switcher, no procedural fill-canvas overlay)
  - about.html / contact.html -> classic pages on src/main.css + src/main.js
Exit code 0 = all pass, 1 = failures (printed).
"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["index.html", "about.html", "contact.html"]

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))


def local_exists(value):
    if not value or value.startswith(("http://", "https://", "//", "#",
                                      "mailto:", "data:", "javascript:")):
        return True
    return (ROOT / value).exists()


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.anchors = []
        self.links = []
        self.scripts = []
        self.imgs = []
        self.meta_names = {}
        self.charset = None
        self.ids = set()
        self.canvases = set()
        self.h1 = self.h3 = 0
        self.doctype = False
        self.lang = None
        self._title = []
        self._intitle = False
        self._in_a = 0
        self.buttons_in_a = 0

    def handle_decl(self, decl):
        if decl.lower().startswith("doctype"):
            self.doctype = True

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "meta":
            if a.get("charset"):
                self.charset = a["charset"].strip().lower()
            n = a.get("name")
            if n:
                self.meta_names.setdefault(n, a.get("content", ""))
        elif tag == "title":
            self._intitle = True
        elif tag == "link":
            self.links.append(a)
        elif tag == "script":
            if a.get("src"):
                self.scripts.append(a["src"])
        elif tag == "img":
            self.imgs.append(a.get("src", ""))
        elif tag == "canvas":
            if a.get("id"):
                self.canvases.add(a["id"])
        elif tag == "a":
            self.anchors.append(a)
            self._in_a += 1
        elif tag == "button" and self._in_a:
            self.buttons_in_a += 1
        elif tag == "h1":
            self.h1 += 1
        elif tag == "h3":
            self.h3 += 1
        if a.get("id"):
            self.ids.add(a["id"])

    def handle_endtag(self, tag):
        if tag == "a" and self._in_a:
            self._in_a -= 1
        elif tag == "title":
            self._intitle = False

    def handle_data(self, data):
        if self._intitle:
            self._title.append(data)

    @property
    def title(self):
        return "".join(self._title).strip()

    def nav_links(self):
        """<a> pointing at site pages, excluding wordmark/button/card links."""
        out = []
        for a in self.anchors:
            href = a.get("href", "")
            if not href.endswith(".html"):
                continue
            cls = (a.get("class") or "").split()
            if "wordmark" in cls or "btn" in cls or "card" in cls:
                continue
            out.append(a)
        return out


def check_common(name, p):
    check(f"{name}: doctype", p.doctype)
    check(f"{name}: lang=en", p.lang == "en")
    check(f"{name}: charset utf-8", p.charset == "utf-8")
    check(f"{name}: viewport meta", "viewport" in p.meta_names)
    check(f"{name}: title set", len(p.title) > 0, p.title)
    desc = p.meta_names.get("description", "")
    check(f"{name}: description >20 chars", len(desc) > 20, f"{len(desc)} chars")
    check(f"{name}: favicon link",
          any("icon" in (l.get("rel") or "").lower() for l in p.links))
    check(f"{name}: exactly one h1", p.h1 == 1, str(p.h1))

    navs = p.nav_links()
    hrefs = {a.get("href") for a in navs}
    check(f"{name}: nav links all pages",
          {"index.html", "about.html", "contact.html"} <= hrefs, str(hrefs))
    actives = [a for a in navs if "active" in (a.get("class") or "").split()]
    check(f"{name}: exactly one active nav link", len(actives) == 1, str(len(actives)))
    check(f"{name}: active matches page",
          bool(actives) and actives[0].get("href") == name)
    check(f"{name}: no <button> inside <a>", p.buttons_in_a == 0, str(p.buttons_in_a))

    bad = [a.get("href") for a in p.anchors if a.get("href") and not local_exists(a["href"])]
    bad += [s for s in p.imgs if not local_exists(s)]
    bad += [l.get("href") for l in p.links
            if l.get("href") and not local_exists(l["href"])]
    check(f"{name}: all local refs exist", not bad, str(bad))

    anchors = [a["href"][1:] for a in p.anchors
               if a.get("href", "").startswith("#") and len(a.get("href", "")) > 1]
    missing = [i for i in anchors if i not in p.ids]
    check(f"{name}: in-page anchors resolve", not missing, str(missing))

    check(f"{name}: footer year span", "year" in p.ids)
    social = [a for a in p.anchors
              if a.get("aria-label") and a.get("href", "").startswith("http")]
    check(f"{name}: >=2 social links with aria-label", len(social) >= 2, str(len(social)))
    ext = [a for a in p.anchors if a.get("href", "").startswith("http")]
    bad_ext = [a.get("href") for a in ext if "noopener" not in (a.get("rel") or "")]
    check(f"{name}: external links rel=noopener", not bad_ext, str(bad_ext))


def check_index(p, raw):
    check("index: self-contained (no src/main.css)",
          not any((l.get("href") or "").endswith("main.css") for l in p.links))
    check("index: no src/main.js", not any(s.endswith("main.js") for s in p.scripts))
    check("index: aurora canvas present", "aurora-canvas" in p.canvases)
    check("index: aurora shader inline", "fragmentShader" in raw)
    banned = ["fill-canvas", "switcher", "sunset", "glacial", "northernsky",
              "localStorage", "auroraConcept", "__auroraSetTheme", "themeParams",
              "SITE_LIGHT_MODE", "PALETTE_INTERVAL", "dusk", "aurora-refs",
              'class="stars"']
    found = [b for b in banned if b in raw]
    check("index: removed overlays/themes absent", not found, str(found))
    check("index: no <button> elements", "<button" not in raw)
    cards = [a for a in p.anchors if "card" in (a.get("class") or "").split()]
    check("index: 3 project cards + 3 h3", len(cards) == 3 and p.h3 == 3,
          f"{len(cards)} cards, {p.h3} h3")
    bad_cards = [a.get("href") for a in cards
                 if not a.get("href", "").startswith("https://github.com/Robotic-ui/")]
    check("index: cards link to repo projects", not bad_cards, str(bad_cards))
    aurora_imgs = [s for s in p.imgs if s.startswith("images/aurora/")]
    check("index: >=3 aurora photos", len(aurora_imgs) >= 3, str(len(aurora_imgs)))


def check_legacy(name, p):
    check(f"{name}: uses src/main.css",
          any((l.get("href") or "").endswith("src/main.css") for l in p.links))
    check(f"{name}: uses src/main.js", any(s.endswith("src/main.js") for s in p.scripts))
    imgs = [s for s in p.imgs if s.startswith("images/")]
    check(f"{name}: >=2 images/ assets", len(imgs) >= 2, str(len(imgs)))


# ---------- run ----------
pages = {}
raws = {}
for name in PAGES:
    path = ROOT / name
    if not path.exists():
        check(f"{name}: exists", False, "missing")
        continue
    raw = path.read_text(encoding="utf-8")
    raws[name] = raw
    p = Page()
    p.feed(raw)
    pages[name] = p
    check_common(name, p)
    if name == "index.html":
        check_index(p, raw)
    else:
        check_legacy(name, p)

check("no page references designs/", not any("designs/" in r for r in raws.values()))

# ---------- shared assets ----------
css = (ROOT / "src" / "main.css").read_text(encoding="utf-8")
check("main.css: balanced braces", css.count("{") == css.count("}"))
check("main.css: .btn rule", bool(re.search(r"\.btn\s*\{", css)))
check("main.css: >=2 media queries", css.count("@media") >= 2)

js = (ROOT / "src" / "main.js").read_text(encoding="utf-8")
check("main.js: balanced braces", js.count("{") == js.count("}"))
check("main.js: balanced parens", js.count("(") == js.count(")"))
js_ids = set(re.findall(r"getElementById\(\s*['\"]([^'\"]+)['\"]", js))
all_ids = set().union(*(p.ids for p in pages.values())) if pages else set()
check("main.js: no dangling getElementById", js_ids <= all_ids, str(js_ids - all_ids))

# ---------- report ----------
passed = sum(1 for _, ok, _ in results if ok)
failed = [(n, d) for n, ok, d in results if not ok]
for n, ok, d in results:
    mark = "PASS" if ok else "FAIL"
    extra = f"  <- {d}" if (d and not ok) else ""
    print(f"  {mark}  {n}{extra}")
print(f"\n{passed}/{len(results)} passed" + ("" if not failed else f" — {len(failed)} FAILED"))
sys.exit(0 if not failed else 1)