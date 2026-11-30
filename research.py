"""
Internet tadqiqot vositalari (Research va Social Media jamoalari uchun).

API kalitsiz ishlaydi:
  - Web qidiruv: DuckDuckGo (zaxira: Bing)
  - YouTube, TikTok va boshqa saytlar: "site:" qidiruvi orqali
  - Reddit, Hacker News, Wikipedia, GitHub, arXiv — ochiq API'lar
  - Topilgan sahifalarni ochib, asosiy matnini o'qiydi; vazifadagi URL'larni ham o'qiydi

Ixtiyoriy kalitlar (.env) — aniqroq natija beradi:
  TAVILY_API_KEY   — agentlar uchun mo'ljallangan qidiruv (sahifa mazmuni bilan)
  BRAVE_API_KEY    — Brave Search API
  YOUTUBE_API_KEY  — YouTube Data API (ko'rishlar soni bilan)
  GITHUB_TOKEN     — GitHub limitini oshiradi
"""
from __future__ import annotations

import html
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from html.parser import HTMLParser

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
TIMEOUT = 15
PAGE_CHARS = 3000      # bitta sahifadan olinadigan matn
MAX_PAGES = 6          # nechta sahifani to'liq o'qish
URL_RX = re.compile(r"https?://[^\s<>\"')\]]+")


# ------------------------------------------------------------------ HTTP
def _get(url: str, *, headers: dict | None = None, data: bytes | None = None, limit: int = 2_000_000) -> tuple[str, str]:
    """(matn, content-type) qaytaradi."""
    h = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.8,ru;q=0.6,uz;q=0.5"}
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        ctype = r.headers.get("Content-Type", "")
        raw = r.read(limit)
        charset = r.headers.get_content_charset() or "utf-8"
    return raw.decode(charset, errors="ignore"), ctype


def _json(url: str, **kw):
    return json.loads(_get(url, **kw)[0])


def _strip(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def _domain(url: str) -> str:
    return urllib.parse.urlparse(url).netloc.removeprefix("www.")


# ------------------------------------------------------------------ HTML -> matn
class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header", "form", "aside", "iframe", "button"}
    BLOCK = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr", "section", "article", "pre", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.skip, self.title, self._in_title = [], 0, "", False
        self.meta_desc = ""

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag == "meta":
            a = dict(attrs)
            if (a.get("name") or a.get("property") or "").lower() in {"description", "og:description"} and not self.meta_desc:
                self.meta_desc = a.get("content", "")
        if tag in self.BLOCK:
            self.parts.append("\n")
        if tag in {"h1", "h2", "h3"}:
            self.parts.append("## ")

    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip:
            self.skip -= 1
        elif tag == "title":
            self._in_title = False
        if tag in self.BLOCK:
            self.parts.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self.skip:
            self.parts.append(data)


def page_text(url: str, max_chars: int = PAGE_CHARS) -> dict:
    """Sahifani ochib, sarlavha va asosiy matnni qaytaradi."""
    try:
        body, ctype = _get(url)
    except Exception as e:
        return {"url": url, "ok": False, "error": f"{type(e).__name__}"}
    if "html" not in ctype and "<html" not in body[:500].lower():
        if "json" in ctype or "text/plain" in ctype:
            return {"url": url, "ok": True, "title": _domain(url), "text": body[:max_chars]}
        return {"url": url, "ok": False, "error": f"HTML emas ({ctype.split(';')[0]})"}
    p = _TextExtractor()
    try:
        p.feed(body)
    except Exception:
        pass
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in "".join(p.parts).splitlines()]
    # menyu va qisqa "chiqindi" qatorlarni tashlaymiz
    lines = [ln for ln in lines if len(ln) > 40 or ln.startswith("## ")]
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if p.meta_desc and p.meta_desc not in text[:500]:
        text = p.meta_desc.strip() + "\n\n" + text
    return {"url": url, "ok": True, "title": _strip(p.title) or _domain(url), "text": text[:max_chars]}


# ------------------------------------------------------------------ qidiruv manbalari
def search_web(q: str, n: int = 8) -> list[dict]:
    """Web qidiruv: Tavily / Brave (kalit bo'lsa) -> DuckDuckGo -> Bing."""
    if os.getenv("TAVILY_API_KEY"):
        try:
            j = json.loads(_get("https://api.tavily.com/search", headers={"Content-Type": "application/json"},
                                data=json.dumps({"api_key": os.environ["TAVILY_API_KEY"], "query": q,
                                                 "max_results": n, "search_depth": "advanced"}).encode())[0])
            return [{"title": r["title"], "url": r["url"], "snippet": r.get("content", "")[:400], "src": "Tavily"}
                    for r in j.get("results", [])]
        except Exception:
            pass
    if os.getenv("BRAVE_API_KEY"):
        try:
            j = _json("https://api.search.brave.com/res/v1/web/search?" + urllib.parse.urlencode({"q": q, "count": n}),
                      headers={"X-Subscription-Token": os.environ["BRAVE_API_KEY"], "Accept": "application/json"})
            return [{"title": _strip(r["title"]), "url": r["url"], "snippet": _strip(r.get("description", "")), "src": "Brave"}
                    for r in j.get("web", {}).get("results", [])[:n]]
        except Exception:
            pass
    for fn in (_ddg, _bing):
        try:
            res = fn(q, n)
            if res:
                return res
        except Exception:
            continue
    return []


def _ddg(q: str, n: int) -> list[dict]:
    body, _ = _get("https://html.duckduckgo.com/html/", data=urllib.parse.urlencode({"q": q}).encode(),
                   headers={"Content-Type": "application/x-www-form-urlencoded", "Referer": "https://html.duckduckgo.com/"})
    out = []
    for block in re.split(r'<div[^>]+class="[^"]*\bresult\b', body)[1:]:
        m = re.search(r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not m:
            continue
        href = html.unescape(m.group(1))
        if "uddg=" in href:
            href = urllib.parse.unquote(urllib.parse.parse_qs(urllib.parse.urlparse(href).query).get("uddg", [href])[0])
        if href.startswith("//"):
            href = "https:" + href
        if "duckduckgo.com/y.js" in href or not href.startswith("http"):
            continue  # reklama
        sn = re.search(r'class="result__snippet"[^>]*>(.*?)</a>', block, re.S)
        out.append({"title": _strip(m.group(2)), "url": href, "snippet": _strip(sn.group(1)) if sn else "", "src": "DuckDuckGo"})
        if len(out) >= n:
            break
    return out


def _bing(q: str, n: int) -> list[dict]:
    body, _ = _get("https://www.bing.com/search?" + urllib.parse.urlencode({"q": q, "setlang": "en"}))
    out = []
    for block in re.findall(r'<li class="b_algo"(.*?)</li>', body, re.S):
        m = re.search(r'<h2[^>]*>\s*<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', block, re.S)
        if not m or not m.group(1).startswith("http"):
            continue
        sn = re.search(r"<p[^>]*>(.*?)</p>", block, re.S)
        out.append({"title": _strip(m.group(2)), "url": html.unescape(m.group(1)), "snippet": _strip(sn.group(1)) if sn else "", "src": "Bing"})
        if len(out) >= n:
            break
    return out


def search_site(q: str, site: str, n: int = 5) -> list[dict]:
    res = search_web(f"{q} site:{site}", n + 3)
    return [r for r in res if site in _domain(r["url"])][:n]


def search_youtube(q: str, n: int = 6) -> list[dict]:
    key = os.getenv("YOUTUBE_API_KEY")
    if key:
        try:
            j = _json("https://www.googleapis.com/youtube/v3/search?" + urllib.parse.urlencode(
                {"part": "snippet", "q": q, "type": "video", "maxResults": n, "order": "relevance", "key": key}))
            ids = [it["id"]["videoId"] for it in j.get("items", [])]
            stats = {}
            if ids:
                s = _json("https://www.googleapis.com/youtube/v3/videos?" + urllib.parse.urlencode(
                    {"part": "statistics", "id": ",".join(ids), "key": key}))
                stats = {v["id"]: v["statistics"] for v in s.get("items", [])}
            return [{"title": html.unescape(it["snippet"]["title"]), "url": f"https://youtu.be/{it['id']['videoId']}",
                     "snippet": f"{it['snippet']['channelTitle']} · {int(stats.get(it['id']['videoId'], {}).get('viewCount', 0)):,} views · "
                                f"{it['snippet']['publishedAt'][:10]} — {it['snippet']['description'][:160]}",
                     "src": "YouTube API"} for it in j.get("items", [])]
        except Exception:
            pass
    return [dict(r, src="YouTube") for r in search_site(q, "youtube.com", n)]


def search_reddit(q: str, n: int = 5) -> list[dict]:
    try:
        j = _json("https://www.reddit.com/search.json?" + urllib.parse.urlencode(
            {"q": q, "sort": "relevance", "t": "year", "limit": n}), headers={"User-Agent": "ai-office-research/1.0"})
        return [{"title": d["title"], "url": "https://www.reddit.com" + d["permalink"],
                 "snippet": f"r/{d['subreddit']} · ⬆{d['score']} · 💬{d['num_comments']} — {(d.get('selftext') or '')[:200]}",
                 "src": "Reddit"} for d in (c["data"] for c in j["data"]["children"])]
    except Exception:
        return [dict(r, src="Reddit") for r in search_site(q, "reddit.com", n)]


def search_hn(q: str, n: int = 5) -> list[dict]:
    j = _json("https://hn.algolia.com/api/v1/search?" + urllib.parse.urlencode({"query": q, "tags": "story", "hitsPerPage": n}))
    return [{"title": h["title"], "url": h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
             "snippet": f"⬆{h.get('points', 0)} · 💬{h.get('num_comments', 0)} · {h.get('created_at', '')[:10]}", "src": "Hacker News"}
            for h in j.get("hits", []) if h.get("title")]


def search_wikipedia(q: str, n: int = 3) -> list[dict]:
    lang = "ru" if re.search(r"[а-яё]", q.lower()) else "en"
    j = _json(f"https://{lang}.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
        "action": "query", "generator": "search", "gsrsearch": q, "gsrlimit": n, "prop": "extracts",
        "exintro": 1, "explaintext": 1, "exlimit": n, "format": "json"}))
    pages = sorted(j.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    return [{"title": p["title"], "url": f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(p["title"].replace(" ", "_")),
             "snippet": (p.get("extract") or "")[:700], "src": "Wikipedia"} for p in pages]


def search_github(q: str, n: int = 5, trending: bool = False) -> list[dict]:
    query = q
    if trending:
        query = f"{q} created:>{(date.today() - timedelta(days=30)).isoformat()}".strip()
    h = {"Accept": "application/vnd.github+json"}
    if os.getenv("GITHUB_TOKEN"):
        h["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    j = _json("https://api.github.com/search/repositories?" + urllib.parse.urlencode(
        {"q": query, "sort": "stars", "order": "desc", "per_page": n}), headers=h)
    return [{"title": it["full_name"], "url": it["html_url"],
             "snippet": f"⭐{it['stargazers_count']:,} · {it.get('language') or '—'} · {(it.get('description') or '')[:160]}",
             "src": "GitHub"} for it in j.get("items", [])]


def search_arxiv(q: str, n: int = 3) -> list[dict]:
    body, _ = _get("http://export.arxiv.org/api/query?" + urllib.parse.urlencode(
        {"search_query": f"all:{q}", "max_results": n, "sortBy": "relevance"}))
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out = []
    for e in ET.fromstring(body).findall("a:entry", ns):
        out.append({"title": _strip(e.findtext("a:title", "", ns)), "url": e.findtext("a:id", "", ns),
                    "snippet": e.findtext("a:published", "", ns)[:10] + " — " + _strip(e.findtext("a:summary", "", ns))[:300],
                    "src": "arXiv"})
    return out


# ------------------------------------------------------------------ yig'uvchi
def _safe(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except Exception:
        return []


def extract_queries(task: str, previous: list | None) -> list[str]:
    """Query Planner agentining `QUERY:` qatorlarini oladi; bo'lmasa vazifaning o'zi."""
    qs = []
    for name, text in reversed(previous or []):
        qs = [q.strip(" \"'`*") for q in re.findall(r"(?im)^\s*[-*\d.)\s]*QUERY:\s*(.+)$", text)]
        if qs:
            break
    if not qs:
        clean = URL_RX.sub("", task).strip()
        qs = [clean[:150]] if clean else []
    return [q for q in dict.fromkeys(qs) if q][:5]


def gather(task: str, previous: list | None = None, mode: str = "research") -> tuple[str, str]:
    """
    mode="research": web + Reddit + HN + Wikipedia + GitHub + arXiv + YouTube
    mode="social":   web + YouTube + TikTok + Reddit + Instagram/X (site: orqali)
    """
    queries = extract_queries(task, previous)
    urls = list(dict.fromkeys(URL_RX.findall(task)))[:5]
    q0 = queries[0] if queries else ""
    trending = bool(re.search(r"trend|yangi|so'nggi|latest|new|hafta|week", task, re.I))
    jobs: dict[str, tuple] = {}
    for i, q in enumerate(queries):
        jobs[f"web:{i}"] = (search_web, q, 6 if i else 8)
    if q0:
        if mode == "social":
            jobs.update({"YouTube": (search_youtube, q0, 6), "TikTok": (search_site, q0, "tiktok.com", 5),
                         "Reddit": (search_reddit, q0, 5), "Instagram": (search_site, q0, "instagram.com", 4),
                         "X / Twitter": (search_site, q0, "x.com", 4)})
        else:
            jobs.update({"YouTube": (search_youtube, q0, 5), "Reddit": (search_reddit, q0, 5),
                         "Hacker News": (search_hn, q0, 5), "Wikipedia": (search_wikipedia, q0, 3),
                         "GitHub": (search_github, q0, 5, trending), "arXiv": (search_arxiv, q0, 3)})

    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {k: ex.submit(_safe, *v) for k, v in jobs.items()}
        page_futs = {u: ex.submit(page_text, u) for u in urls}
        results = {k: f.result() for k, f in futs.items()}
        given_pages = [f.result() for f in page_futs.values()]

    web, seen = [], set(urls)
    for i in range(len(queries)):
        for r in results.get(f"web:{i}", []):
            if r["url"] not in seen:
                seen.add(r["url"])
                web.append(r)
    channels = {k: v for k, v in results.items() if not k.startswith("web:") and v}

    # eng yaxshi web natijalarni to'liq o'qiymiz
    to_read = [r["url"] for r in web if not re.search(r"youtube\.com|youtu\.be|tiktok\.com|instagram\.com|x\.com|reddit\.com", r["url"])]
    with ThreadPoolExecutor(max_workers=6) as ex:
        read_pages = list(ex.map(page_text, to_read[:MAX_PAGES]))
    pages = [p for p in given_pages + read_pages if p.get("ok") and len(p.get("text", "")) > 200]

    # ---------- natija: manbalar raqamlangan ([n]) ----------
    sources, idx = [], {}

    def ref(url, title):
        if url not in idx:
            sources.append((url, title))
            idx[url] = len(sources)
        return idx[url]

    disp = ["**🔎 So'rovlar:** " + (" · ".join(f"`{q}`" for q in queries) or "—")]
    if urls:
        disp.append("**🔗 Vazifadagi havolalar:** " + ", ".join(urls))
    ctx = [f"# Internet tadqiqot natijalari\nSo'rovlar: {queries}\nSana: {date.today().isoformat()}\n"
           "Har bir manba [n] raqami bilan belgilangan — tahlilda shu raqamlar bilan iqtibos keltiring."]

    if web:
        disp += ["", f"### 🌐 Web ({len(web)})", "| # | Sahifa | Sayt |", "|---|---|---|"]
        ctx.append("\n## Web qidiruv natijalari")
        for r in web[:16]:
            n = ref(r["url"], r["title"])
            disp.append(f"| [{n}] | [{r['title'][:80]}]({r['url']}) | {_domain(r['url'])} |")
            ctx.append(f"[{n}] {r['title']} — {r['url']}\n{r['snippet']}")
    for name, items in channels.items():
        disp += ["", f"### {name} ({len(items)})"]
        ctx.append(f"\n## {name}")
        for r in items:
            n = ref(r["url"], r["title"])
            disp.append(f"- [{n}] [{r['title'][:90]}]({r['url']}) — {r['snippet'][:110]}")
            ctx.append(f"[{n}] {r['title']} — {r['url']}\n{r['snippet']}")
    if pages:
        disp += ["", f"### 📄 To'liq o'qilgan sahifalar ({len(pages)})"]
        ctx.append("\n## To'liq o'qilgan sahifalar (asosiy matn)")
        for p in pages:
            n = ref(p["url"], p["title"])
            disp.append(f"- [{n}] {p['title'][:90]} — {len(p['text'])} belgi")
            ctx.append(f"\n### [{n}] {p['title']} — {p['url']}\n{p['text']}")
    failed = [p for p in given_pages if not p.get("ok")]
    if failed:
        disp.append("\n⚠️ Ochilmagan havolalar: " + ", ".join(f"{p['url']} ({p['error']})" for p in failed))
    if not sources:
        disp.append("\n⚠️ Internetdan hech narsa olinmadi (tarmoq yoki qidiruv tizimi javob bermadi). "
                    "Tahlil faqat vazifa matni va Brain asosida davom etadi.")
    ctx.append("\n## Manbalar ro'yxati\n" + "\n".join(f"[{i}] {t} — {u}" for i, (u, t) in enumerate(sources, 1)))
    return "\n".join(disp), "\n".join(ctx)
