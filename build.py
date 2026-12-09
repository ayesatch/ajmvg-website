#!/usr/bin/env python3
"""Builds the AJM Venture Group website into ./docs (served by GitHub Pages).

Static pages are defined below. Insights are Markdown files with a
front-matter header, kept in:
  content/insights/macro-monitor/<YYYY-MM>.md   -> /insights/macro-monitor/<YYYY-MM>/
  content/insights/daily-brief/<YYYY-MM-DD>.md  -> /insights/daily-brief/<YYYY-MM-DD>/
Front matter (between '---' lines): title, date (YYYY-MM-DD), description.
Images referenced by a post go in content/insights/<series>/img/ and are copied
to /insights/<series>/img/.

The public contact email is read from config.txt (line: contact_email=...).
Run: python3 build.py
"""
import datetime as dt
import html
import json
import pathlib
import re
import shutil

import markdown
from jinja2 import Environment, BaseLoader

ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "docs"
SITE = "https://ajmventuregroup.com"
NAME = "AJM Venture Group"
LINKEDIN = "https://www.linkedin.com/company/ajm-venture-group/"


def read_config():
    cfg = {}
    f = ROOT / "config.txt"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                cfg[k.strip()] = v.strip()
    return cfg


CFG = read_config()
CONTACT = CFG.get("contact_email", "")

NAV = [
    ("The Firm", "/the-firm/"),
    ("Service Areas", "/service-areas/"),
    ("Our Approach", "/our-approach/"),
    ("Investment Philosophy", "/investment-philosophy/"),
    ("Portfolio", "/portfolio/"),
    ("Insights", "/insights/"),
    ("Contact", "/contact/"),
]

SERIES = {
    "macro-monitor": {
        "name": "AJMVG Macro Monitor",
        "blurb": "A monthly review of the economic and market conditions that shape transactions, company finance and fund formation.",
    },
    "daily-brief": {
        "name": "AJMVG Daily Brief",
        "blurb": "A short daily read on the day's market moves and economic data, published after the US close.",
    },
    "how-markets-connect": {
        "name": "How Markets Connect",
        "blurb": "Short explainers on how rates, currencies, commodities, credit and equities affect one another, and what to watch.",
    },
}

DISCLAIMER = (
    "This material is for general informational purposes only and does not constitute investment, "
    "legal, tax or accounting advice, or an offer or solicitation to buy or sell any security. "
    "See <a href=\"/disclosures/\">Disclosures</a>."
)

BASE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ title }}</title>
<meta name="description" content="{{ description }}">
<link rel="canonical" href="{{ site }}{{ path }}">
<meta property="og:type" content="{{ og_type }}">
<meta property="og:site_name" content="{{ name }}">
<meta property="og:title" content="{{ title }}">
<meta property="og:description" content="{{ description }}">
<meta property="og:url" content="{{ site }}{{ path }}">
<meta property="og:image" content="{{ site }}{{ og_image }}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="32x32" href="/assets/img/favicon-32.png">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="preload" href="/assets/fonts/cormorant-garamond-latin-600-italic.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/jost-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/site.css?v={{ ver }}">
{% if jsonld %}<script type="application/ld+json">{{ jsonld }}</script>{% endif %}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/" aria-label="AJM Venture Group home"><span class="mark">AJM</span><span class="sub">VENTURE GROUP</span></a>
    <button class="menu-toggle" aria-label="Menu" aria-expanded="false" aria-controls="nav"><span></span><span></span><span></span></button>
    <nav class="nav" id="nav" aria-label="Main">
      {% for label, href in nav %}<a href="{{ href }}"{% if section == href %} aria-current="page"{% endif %}>{{ label }}</a>{% endfor %}
    </nav>
  </div>
</header>
<main id="main">
{{ body }}
</main>
<footer class="site-footer">
  <div class="wrap">
    <div class="foot-top">
      <a class="brand" href="/" aria-label="AJM Venture Group home"><span class="mark">AJM</span><span class="sub">VENTURE GROUP</span></a>
      <div class="foot-nav">
        {% for label, href in nav %}<a href="{{ href }}">{{ label }}</a>{% endfor %}
        <a href="{{ linkedin }}" rel="noopener">LinkedIn</a>
        <a href="/disclosures/">Disclosures</a>
        <a href="/privacy/">Privacy Policy</a>
      </div>
    </div>
    <div class="foot-legal">
      <p>&copy; {{ year }} AJM Venture Group. All rights reserved. New York, NY.</p>
      <p>Content on this website is for general informational purposes only and is not investment, legal, tax or accounting advice, or an offer or solicitation to buy or sell any security. <a href="/disclosures/">Disclosures</a></p>
    </div>
  </div>
</footer>
<script>
(function(){var b=document.querySelector('.menu-toggle'),n=document.getElementById('nav');
if(b){b.addEventListener('click',function(){var o=n.classList.toggle('open');b.setAttribute('aria-expanded',o)});}})();
</script>
</body>
</html>
"""

env = Environment(loader=BaseLoader(), autoescape=False)
base_t = env.from_string(BASE)


def band(title, eyebrow="", sub=""):
    e = f'<p class="eyebrow">{eyebrow}</p>' if eyebrow else ""
    s = f'<p class="sub">{sub}</p>' if sub else ""
    return f'<div class="band"><div class="wrap">{e}<h1>{title}</h1>{s}</div></div>'


def ul(items):
    return '<ul class="list">' + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


SERVICES = {
    "Business Advisory Services": [
        "Financial Advisory &amp; Operations",
        "Financial Modeling",
        "Quality of Earnings &amp; Transaction Diligence",
        "ERP &amp; Accounting Systems Implementation",
        "Corporate Infrastructure Setup",
        "Bank Accounts, IT Security, Currency Optimization",
    ],
    "Fund Structuring &amp; Tax": [
        "Fund Formation &amp; LP Economics",
        "Partnership Taxation",
        "Federal, Multi-State &amp; International Compliance",
        "High-Net-Worth Individual Tax",
        "Organizational Structuring &amp; Planning",
        "Reporting Obligations for Corporate Filers",
    ],
    "CFO Services": [
        "Go-To-Market Strategy",
        "Fundraising &amp; Investor Materials",
        "Investor Relations &amp; Board Reporting",
        "Acquisitions, Partnerships &amp; Divestitures",
        "International Compliance &amp; Reporting",
        "Scenario Analysis &amp; Expansion Planning",
    ],
}

SERVICE_SHORT = {
    "Business Advisory Services": "Diligence, financial modeling, systems and the operating infrastructure behind a growing company.",
    "Fund Structuring &amp; Tax": "Fund formation, LP economics, partnership taxation and multi-jurisdiction compliance.",
    "CFO Services": "The finance function for growth companies, from investor materials and board reporting to transactions.",
}


def latest_pubs(posts, n=3):
    return sorted(posts, key=lambda p: p["date"], reverse=True)[:n]


def pub_list(items):
    if not items:
        return '<p class="empty">Publications will be listed here.</p>'
    li = []
    for p in items:
        d = p["date"].strftime("%B %-d, %Y") if p["series"] == "daily-brief" else p["date"].strftime("%B %Y")
        li.append(
            f'<li><a href="{p["path"]}"><span class="date">{d}</span>'
            f'<span><span class="t">{html.escape(p["title"])}</span>'
            f'<span class="d">{html.escape(p["description"])}</span></span></a></li>'
        )
    return '<ul class="pub-list">' + "".join(li) + "</ul>"


def page_home(posts):
    svc = "".join(f'<a href="/service-areas/"><h3>{k}</h3><p>{v}</p></a>' for k, v in SERVICE_SHORT.items())
    monitors = [p for p in posts if p["series"] == "macro-monitor"]
    briefs = [p for p in posts if p["series"] == "daily-brief"]
    latest = latest_pubs(monitors, 1) + latest_pubs(briefs, 2)
    return f"""
<div class="hero"><div class="wrap">
  <h1>AJM Venture Group</h1>
  <p class="lede">Private Capital &amp; Advisory</p>
  <p class="intro">A New York-based private capital and advisory firm. AJMVG invests at the pre-seed and seed stages and serves as the finance function for its portfolio companies, and advises investment funds and operating companies on fund formation, partnership taxation and transaction diligence.</p>
  <a class="btn" href="/the-firm/">The Firm</a>
</div></div>
<section class="block"><div class="wrap">
  <p class="eyebrow">Service Areas</p>
  <div class="service-cta">{svc}</div>
</div></section>
<section class="block alt"><div class="wrap">
  <div class="split">
    <div><p class="eyebrow">Investment Thesis</p><h2>Hands-on financial leadership for early-stage companies</h2></div>
    <div class="prose"><p>AJMVG invests in early-stage companies with defensible technology in regulated and industrial markets, where hands-on financial leadership shortens the path to scale and to an institutional round.</p>
    <p><a class="more" href="/investment-philosophy/">Investment Philosophy</a></p></div>
  </div>
</div></section>
<section class="block"><div class="wrap">
  <p class="eyebrow">Insights</p>
  <h2>Latest Research</h2>
  <p class="prose" style="color:var(--muted);margin-bottom:32px">The AJMVG Macro Monitor and Daily Brief cover the economic and market conditions that shape transactions, company finance and fund formation.</p>
  {pub_list(latest)}
  <p style="margin-top:28px"><a class="more" href="/insights/">All Insights</a></p>
</div></section>
"""


def page_firm():
    return band("The Firm") + """
<section class="block"><div class="wrap">
  <div class="split">
    <div><p class="eyebrow">Firm History</p><h2>Private capital and advisory, founded in 2021</h2></div>
    <div class="prose">
      <p>AJM Venture Group is a New York-based private capital and advisory firm founded in 2021. The firm invests at the pre-seed and seed stages and serves as the finance function for its portfolio companies, providing CFO, tax and fundraising support from formation through institutional rounds.</p>
      <p>AJMVG also advises investment funds and operating companies on fund formation, partnership taxation and transaction diligence, drawing on its founder's experience in the private equity and tax practices of Deloitte, EY and PwC.</p>
    </div>
  </div>
</div></section>
<section class="block alt"><div class="wrap">
  <p class="eyebrow">The Team</p>
  <div class="split">
    <div class="portrait"><img src="/assets/img/anthony-musacchio.jpg" width="900" height="1350" alt="Anthony J. Musacchio, Managing Partner" loading="lazy"></div>
    <div class="prose">
      <h2 style="margin-bottom:8px">Anthony J. Musacchio</h2>
      <p class="person-title">Managing Partner</p>
      <p>Anthony founded AJM Venture Group in 2021 and serves as Chief Financial Officer and a board member of portfolio companies Quix Labs and Cryo X Co. He leads each company's finance, tax and fundraising functions and has built both from inception.</p>
      <p>His career has been spent in private equity and corporate tax, with roles at Deloitte, Ernst &amp; Young, PwC and Assured Guaranty covering fund structures, cross-border reporting, public company tax provisions and high-net-worth clients. He continues to work with private equity groups on partnership tax and compliance.</p>
      <p>Anthony holds an MS in Professional Accounting from Syracuse University's Whitman School of Management and a BS in Accountancy, cum laude, from LIU Post.</p>
    </div>
  </div>
</div></section>
"""


def page_services():
    cols = "".join(f'<div class="col"><h3>{k}</h3>{ul(v)}</div>' for k, v in SERVICES.items())
    return band("Service Areas") + f"""
<section class="block"><div class="wrap">
  <p class="eyebrow" style="text-align:center;margin-bottom:48px">Areas of Expertise</p>
  <div class="cols">{cols}</div>
</div></section>
<section class="block alt"><div class="wrap" style="text-align:center">
  <h2>Discuss an engagement</h2>
  <p style="color:var(--muted);margin:0 0 28px">Contact the firm to discuss advisory, fund or CFO services.</p>
  <a class="btn dark" href="/contact/">Contact</a>
</div></section>
"""


def page_approach():
    return band("Our Approach") + """
<section class="block"><div class="wrap">
  <div class="split">
    <div><h2>Work Closely, Build Trust</h2></div>
    <div class="prose"><p>AJM Venture Group works directly alongside company management. The firm takes on the finance function for its portfolio companies, building the books, reporting and tax compliance from inception and using automation to keep back-office costs low. When a company raises capital, AJMVG leads the process from the CFO seat, from the financial model and investor materials through closing.</p></div>
  </div>
</div></section>
<section class="block alt"><div class="wrap">
  <div class="cols two">
    <div class="col"><h3>Rooted in Fundamentals</h3><p>AJM Venture Group evaluates prospective investments on fundamentals: the team, product-market fit, unit economics and the defensibility of the company's intellectual property. Diligence pairs a detailed review of the business with a view on the market and regulatory environment it will operate in.</p></div>
    <div class="col"><h3>Active Ownership</h3><p>AJM Venture Group holds a small number of positions and stays involved in each, typically through a board seat and an operating role. This lets the firm make decisions quickly as companies grow and support them through each stage of financing.</p></div>
  </div>
</div></section>
"""


def page_philosophy():
    return band("Investment Philosophy") + f"""
<section class="block"><div class="wrap">
  <p class="eyebrow" style="text-align:center">Investment Thesis</p>
  <blockquote class="thesis">AJMVG invests in early-stage companies with defensible technology in regulated and industrial markets, where hands-on financial leadership shortens the path to scale and to an institutional round.</blockquote>
</div></section>
<section class="block alt"><div class="wrap">
  <div class="cols">
    <div class="col"><h3>Investment Structure</h3>{ul(["Stage: Pre-Seed to Seed", "Check Size: $10,000 – $100,000", "Board Seat or Operating Role (Where Applicable)", "SAFE, Convertible Note or Priced Equity", "FAST Agreement Alongside Investment"])}</div>
    <div class="col"><h3>Investment Criteria</h3>{ul(["Committed Founding Team With Domain Experience", "Proprietary Technology &amp; Intellectual Property", "Clear Path to Revenue &amp; Sound Unit Economics", "Access to Tax Incentives, Credits or Non-Dilutive Funding", "Specialized Regulatory Environment"])}</div>
    <div class="col"><h3>Industries of Focus</h3>{ul(["Healthcare &amp; Life Sciences", "Climate &amp; Clean Infrastructure", "Advanced Materials &amp; Industrial Products", "Consumer Products", "Financial Services"])}</div>
  </div>
</div></section>
"""


def page_portfolio():
    return band("Portfolio Companies") + """
<section class="block"><div class="wrap">
  <div class="cards">
    <div class="card"><div class="logo"><img src="/assets/img/cryo-x.png" alt="Cryo X Co. logo" width="800" height="132"></div>
      <p>Passive daytime radiative cooling (PDRC) coatings that reflect sunlight and lower surface temperatures without energy input. Sold direct-to-consumer and to commercial and government buyers.</p>
      <span class="meta">Climate &amp; Advanced Materials</span>
      <a class="more visit" href="https://cryox.co" rel="noopener" target="_blank">Visit Cryo X</a></div>
    <div class="card"><div class="logo"><img src="/assets/img/quix-labs.png" alt="Quix Labs logo" width="800" height="159"></div>
      <p>Developer of Quixotic, a pharmacy-led nicotine reduction platform sold through pharmacies in the United Kingdom.</p>
      <span class="meta">Healthcare &amp; Life Sciences</span>
      <a class="more visit" href="https://quixlabs.com" rel="noopener" target="_blank">Visit Quix Labs</a></div>
  </div>
</div></section>
"""


def page_contact():
    mail = (f'<div class="contact-item"><span class="k">Email</span><a href="mailto:{CONTACT}">{CONTACT}</a></div>'
            if CONTACT else "")
    return band("Contact") + f"""
<section class="block"><div class="wrap">
  <div class="contact-grid">
    <div><h2>Get in touch</h2><p style="color:var(--muted)">For advisory, fund or CFO engagements, or investment inquiries, please contact the firm with a brief summary of your needs.</p></div>
    <div>
      {mail}
      <div class="contact-item"><span class="k">LinkedIn</span><a href="{LINKEDIN}" rel="noopener">AJM Venture Group</a></div>
      <div class="contact-item"><span class="k">Location</span><span style="font-size:19px">New York</span></div>
    </div>
  </div>
</div></section>
"""


def page_disclosures():
    return band("Disclosures") + """
<section class="block"><div class="wrap prose">
<h3>General Information</h3>
<p>The content on this website, including the AJMVG Macro Monitor, the AJMVG Daily Brief and any other commentary, charts or data (together, "Content"), is provided by AJM Venture Group ("AJMVG") for general informational purposes only. It does not constitute investment, legal, tax, accounting or other professional advice, and it is not a recommendation or an offer or solicitation to buy or sell any security, financial instrument or interest in any fund or investment vehicle.</p>
<p>The Content does not take into account the investment objectives, financial situation or needs of any particular person. Readers should consult their own advisers before making any investment, legal, tax or accounting decision.</p>
<h3>Views and Data</h3>
<p>Views expressed are those of AJMVG as of the date of publication and may change without notice. AJMVG has no obligation to update the Content. Data is drawn from public and third-party sources believed to be reliable, but AJMVG does not guarantee its accuracy or completeness. Charts and figures are for illustration only. Forward-looking statements are subject to risks and uncertainties, and actual results may differ materially. Past performance is not indicative of future results.</p>
<h3>Positions</h3>
<p>AJMVG and its personnel may hold positions in securities, asset classes or companies discussed in the Content, including AJMVG portfolio companies, and may change those positions at any time without notice.</p>
<h3>Professional Services</h3>
<p>AJMVG is not a law firm or a certified public accounting firm. Engagement-specific advice is provided only under a written engagement agreement, and clients are directed to outside counsel where legal advice is required.</p>
<h3>Third-Party Links</h3>
<p>Links to third-party websites are provided for convenience. AJMVG does not endorse and is not responsible for their content.</p>
</div></section>
"""


def page_privacy():
    how = (f'email <a href="mailto:{CONTACT}">{CONTACT}</a>' if CONTACT else "contact us through the details on our Contact page")
    return band("Privacy Policy") + f"""
<section class="block"><div class="wrap prose">
<p><em>Last updated {dt.date.today().strftime('%B %-d, %Y')}</em></p>
<h3>Information We Collect</h3>
<p>This website does not use cookies, advertising trackers or analytics tools, and it does not collect personal information from visitors. If you contact AJM Venture Group, we receive the information you choose to send, such as your name, email address and the contents of your message.</p>
<h3>How We Use Information</h3>
<p>We use information you send us only to respond to your inquiry and to manage any resulting business relationship. We do not sell or rent personal information.</p>
<h3>Service Providers</h3>
<p>The website is hosted by a third-party provider that may process standard technical data, such as IP addresses, to deliver and secure the site. This provider processes data under their own privacy policies.</p>
<h3>Retention and Requests</h3>
<p>We keep correspondence only as long as needed for the purposes above or as required by law. To ask about, correct or delete information we hold about you, {how}.</p>
<h3>Changes</h3>
<p>We may update this policy from time to time. The date above shows when it was last revised.</p>
</div></section>
"""


def parse_post(path, series):
    raw = path.read_text(encoding="utf-8")
    meta, body = {}, raw
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip('"')
        body = m.group(2)
    slug = path.stem
    date = dt.date.fromisoformat(meta.get("date") or (slug + "-01" if len(slug) == 7 else slug))
    return {
        "series": series, "slug": slug,
        "title": meta.get("title", SERIES[series]["name"]),
        "description": meta.get("description", SERIES[series]["blurb"]),
        "date": date, "body_md": body,
        "path": f"/insights/{series}/{slug}/",
    }


def load_posts():
    posts = []
    for series in SERIES:
        d = ROOT / "content" / "insights" / series
        for f in sorted(d.glob("*.md")):
            posts.append(parse_post(f, series))
    return posts


def render_post(p):
    body = markdown.markdown(p["body_md"], extensions=["tables", "attr_list"])
    dstr = p["date"].strftime("%A, %B %-d, %Y") if p["series"] == "daily-brief" else p["date"].strftime("%B %Y")
    series_name = SERIES[p["series"]]["name"]
    # When the title already names the series, show it as the heading with no small label above it.
    shown = p["title"]
    eyebrow = "" if shown.lower().startswith(series_name.lower()) else series_name
    byline = "AJM Venture Group" if dstr.lower() in shown.lower() else f"{dstr} &middot; AJM Venture Group"
    heading = html.escape(shown)
    if not eyebrow and ":" in shown:
        first, rest = shown.split(":", 1)
        heading = f'{html.escape(first.strip())}<br><span style="font-size:.68em">{html.escape(rest.strip())}</span>'
    return band(heading, eyebrow) + f"""
<section class="block"><div class="wrap">
<article class="pub">
<p class="byline">{byline}</p>
{body}
<p class="disclaimer">{DISCLAIMER}</p>
<p style="margin-top:28px"><a class="more" href="/insights/{p['series']}/">More from {SERIES[p['series']]['name']}</a></p>
</article>
</div></section>
"""


def page_insights(posts):
    mm = latest_pubs([p for p in posts if p["series"] == "macro-monitor"], 1)
    db = latest_pubs([p for p in posts if p["series"] == "daily-brief"], 1)
    hm = latest_pubs([p for p in posts if p["series"] == "how-markets-connect"], 1)
    hm_section = "" if not hm else f"""<section class="block"><div class="wrap">
  <h2>{SERIES['how-markets-connect']['name']}</h2>
  <p style="color:var(--muted);max-width:720px;margin:0 0 32px">{SERIES['how-markets-connect']['blurb']}</p>
  {pub_list(hm)}
  <p style="margin-top:28px"><a class="more" href="/insights/how-markets-connect/">Explainer Archive</a></p>
</div></section>
"""
    return band("Insights", "", "Research and commentary on the economic and market conditions that affect transactions, company finance and fund formation.") + f"""
<section class="block"><div class="wrap">
  <h2>{SERIES['macro-monitor']['name']}</h2>
  <p style="color:var(--muted);max-width:720px;margin:0 0 32px">{SERIES['macro-monitor']['blurb']}</p>
  {pub_list(mm)}
  <p style="margin-top:28px"><a class="more" href="/insights/macro-monitor/">Macro Monitor Archive</a></p>
</div></section>
<section class="block alt"><div class="wrap">
  <h2>{SERIES['daily-brief']['name']}</h2>
  <p style="color:var(--muted);max-width:720px;margin:0 0 32px">{SERIES['daily-brief']['blurb']}</p>
  {pub_list(db)}
  <p style="margin-top:28px"><a class="more" href="/insights/daily-brief/">Daily Brief Archive</a></p>
</div></section>
{hm_section}"""


def month_groups(items):
    """Daily Brief archive: one collapsible group per month, newest month open."""
    groups = []
    for p in items:
        key = p["date"].strftime("%B %Y")
        if not groups or groups[-1][0] != key:
            groups.append((key, []))
        groups[-1][1].append(p)
    out = []
    for i, (label, ps) in enumerate(groups):
        n = len(ps)
        out.append(
            f'<details class="month"{" open" if i == 0 else ""}><summary>{label}'
            f'<span class="count">{n} brief{"s" if n != 1 else ""}</span></summary>{pub_list(ps)}</details>'
        )
    return "".join(out)


def page_series(series, posts):
    items = latest_pubs([p for p in posts if p["series"] == series], 100000)
    listing = month_groups(items) if series == "daily-brief" and items else pub_list(items)
    return band(SERIES[series]["name"], "Insights", SERIES[series]["blurb"]) + f"""
<section class="block"><div class="wrap">{listing}</div></section>
"""


def redirect(to):
    return (f'<!doctype html><meta charset="utf-8"><title>Redirecting</title>'
            f'<link rel="canonical" href="{SITE}{to}"><meta name="robots" content="noindex">'
            f'<meta http-equiv="refresh" content="0; url={to}">')


def write(path, title, description, body, section="", og_type="website", jsonld=""):
    out = OUT / path.lstrip("/") if path.endswith(".html") else OUT / path.lstrip("/") / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(base_t.render(
        title=title, description=description, body=body, path=path, section=section,
        site=SITE, name=NAME, nav=NAV, year=dt.date.today().year, linkedin=LINKEDIN,
        og_type=og_type, og_image="/assets/img/favicon-512.png", jsonld=jsonld,
        ver=dt.datetime.now().strftime("%Y%m%d%H%M")), encoding="utf-8")
    return path


def apply_base(root):
    """Prefix root-relative links when the site is served from a sub-path (preview only)."""
    base = CFG.get("base_path", "").rstrip("/")
    if not base:
        return
    for f in root.rglob("*"):
        if f.suffix in (".html", ".css"):
            t = f.read_text(encoding="utf-8")
            for a in ('href="/', 'src="/', 'url=/', 'url(/'):
                t = t.replace(a, a[:-1] + base + "/")
            f.write_text(t, encoding="utf-8")


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "assets", OUT / "assets")
    if (ROOT / "static").exists():
        for f in (ROOT / "static").iterdir():
            shutil.copy(f, OUT / f.name)
    posts = load_posts()
    urls = []
    org = json.dumps({"@context": "https://schema.org", "@type": "Organization", "name": NAME,
                      "url": SITE + "/", "logo": SITE + "/assets/img/favicon-512.png", "sameAs": [LINKEDIN]})
    urls.append(write("/", "AJM Venture Group | Private Capital & Advisory",
                      "AJM Venture Group is a New York-based private capital and advisory firm providing CFO services, fund structuring and tax, and business advisory services.",
                      page_home(posts), jsonld=org))
    urls.append(write("/the-firm/", "The Firm | AJM Venture Group", "History of AJM Venture Group and its Managing Partner, Anthony J. Musacchio.", page_firm(), "/the-firm/"))
    urls.append(write("/service-areas/", "Service Areas | AJM Venture Group", "Business advisory services, fund structuring and tax, and CFO services from AJM Venture Group.", page_services(), "/service-areas/"))
    urls.append(write("/our-approach/", "Our Approach | AJM Venture Group", "How AJM Venture Group works alongside company management and evaluates investments.", page_approach(), "/our-approach/"))
    urls.append(write("/investment-philosophy/", "Investment Philosophy | AJM Venture Group", "AJM Venture Group's investment thesis, structure, criteria and industries of focus.", page_philosophy(), "/investment-philosophy/"))
    urls.append(write("/portfolio/", "Portfolio | AJM Venture Group", "AJM Venture Group portfolio companies: Cryo X Co. and Quix Labs.", page_portfolio(), "/portfolio/"))
    urls.append(write("/contact/", "Contact | AJM Venture Group", "Contact AJM Venture Group about advisory, fund, CFO or investment inquiries.", page_contact(), "/contact/"))
    urls.append(write("/insights/", "Insights | AJM Venture Group", "The AJMVG Macro Monitor and Daily Brief: research on economic and market conditions for transactions, company finance and fund formation.", page_insights(posts), "/insights/"))
    for s in SERIES:
        if s == "how-markets-connect" and not any(p["series"] == s for p in posts):
            continue
        urls.append(write(f"/insights/{s}/", f"{SERIES[s]['name']} | AJM Venture Group", SERIES[s]["blurb"], page_series(s, posts), "/insights/"))
        img = ROOT / "content" / "insights" / s / "img"
        if img.exists():
            shutil.copytree(img, OUT / "insights" / s / "img")
    for p in posts:
        ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": p["title"],
                         "datePublished": p["date"].isoformat(),
                         "author": {"@type": "Organization", "name": NAME},
                         "publisher": {"@type": "Organization", "name": NAME},
                         "mainEntityOfPage": SITE + p["path"]})
        sname = SERIES[p['series']]['name']
        ptitle = p['title'] if p['title'].lower().startswith(sname.lower()) else f"{p['title']} | {sname}"
        urls.append(write(p["path"], f"{ptitle} | AJM Venture Group", p["description"], render_post(p), "/insights/", "article", ld))
    briefs = latest_pubs([p for p in posts if p["series"] == "daily-brief"], 1)
    if briefs:
        d = OUT / "insights" / "daily-brief" / "latest"
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(redirect(briefs[0]["path"]))
    urls.append(write("/disclosures/", "Disclosures | AJM Venture Group", "Disclosures for AJM Venture Group website content and publications.", page_disclosures()))
    urls.append(write("/privacy/", "Privacy Policy | AJM Venture Group", "Privacy policy for the AJM Venture Group website.", page_privacy()))
    (OUT / "home").mkdir(exist_ok=True)
    (OUT / "home" / "index.html").write_text(redirect("/"))
    write("/404.html", "Page Not Found | AJM Venture Group", "Page not found.", band("Page Not Found") +
          '<section class="block"><div class="wrap" style="text-align:center"><p>The page you requested could not be found.</p><a class="btn dark" href="/">Home</a></div></section>')
    today = dt.date.today().isoformat()
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"<url><loc>{SITE}{u}</loc><lastmod>{today}</lastmod></url>" for u in urls]
    sm.append("</urlset>")
    (OUT / "sitemap.xml").write_text("\n".join(sm))
    (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")
    if CFG.get("custom_domain"):
        (OUT / "CNAME").write_text(CFG["custom_domain"] + "\n")
    (OUT / ".nojekyll").write_text("")
    apply_base(OUT)
    print(f"Built {len(urls)} pages, {len(posts)} posts -> {OUT}")


if __name__ == "__main__":
    main()
