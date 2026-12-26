"""Builds index.html (the whole site) from content.json. Run: python build/build_site.py"""
import json
import os
import re
from collections import OrderedDict
from html import escape

SITE_URL = "https://nvmnjm.github.io"
FONT_CSS = "https://fonts.googleapis.com/css2?family=Source+Sans+3:ital,wght@0,400;0,600;1,400&display=swap"
FONT = '"Source Sans 3","Segoe UI",Helvetica,Arial,sans-serif'

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
with open(os.path.join(HERE, "content.json"), encoding="utf-8") as f:
    C = json.load(f)
with open(os.path.join(HERE, "pubmed_ids.json"), encoding="utf-8") as f:
    PMID = {r["doi"].lower(): (r.get("pmid"), r.get("pmcid")) for r in json.load(f)}


def e(s):
    return escape(str(s), quote=True)


def link(url, text):
    ext = "" if url.startswith(("#", "mailto:")) else ' target="_blank" rel="noopener"'
    return f'<a href="{e(url)}"{ext}>{text}</a>'


def prose(s):
    """Plain text with [words](address) links."""
    return re.sub(r"\[([^\]]+)\]\(((?:[^()]|\([^()]*\))+)\)", lambda m: link(m[2].replace("&amp;", "&"), m[1]), e(s))


GROUPS = OrderedDict((g["key"], g) for g in C["groups"])
PAPERS = [g for k, g in GROUPS.items() if k != "abstracts"]
ABSTRACTS = GROUPS["abstracts"]["items"]

PAGES = [  # route, menu label, page title, line on the home page
    ("publications", "Publications", "Publications", "Original research, reviews, and consortium papers."),
    ("abstracts", "Abstracts", "Conference abstracts", "Cardiology, hematology, oncology, gastroenterology, and other meetings."),
    ("experience", "Experience", "Experience", "Research and clinical training, education, and skills."),
    ("activities", "Activities", "Activities and awards", "Peer review, mentoring, and medical college activities."),
]
MOVED = {"profile": "home", "news": "home", "contact": "home", "skills": "experience", "service": "activities"}  # old addresses still work


# ---------------------------------------------------------------- pages
def nav_html():
    items = [("home", "Home")] + [(r, label) for r, label, *_ in PAGES]
    return f'<header><a class="name" href="#home">{e(C["name"])}, {e(C["credentials"])}</a><nav aria-label="Pages">' + "".join(f'<a href="#{r}" data-route="{r}">{e(t)}</a>' for r, t in items) + "</nav></header>"


def page(route, title, body):
    return f'<section class="view wrap" id="{route}" aria-labelledby="h-{route}"><h1 id="h-{route}" tabindex="-1">{e(title)}</h1>{body}</section>'


def news_html(n):
    return f'<li><span class="when">{e(n["date"])}</span><span>{prose(n["text"])}</span></li>'


def home_html():
    links = "".join(f'<li>{link(s["url"], e(s["display"] if s["key"] == "email" else s["label"]))}</li>' for s in C["socials"])
    return (
        '<section class="view wrap home" id="home" aria-labelledby="h-home">'
        f'<h1 id="h-home" class="vh" tabindex="-1">{e(C["name"])}, {e(C["credentials"])}</h1>'
        '<div class="intro"><img src="assets/najam-gohar.jpg" alt="Portrait of Najam Gohar" width="762" height="974">'
        f'<p class="role"><b>{e(C["role"])}</b><br>{e(C["department"])}<br>{e(C["institution"])}</p></div>'
        "<h2>About</h2>" + "".join(f"<p>{prose(p)}</p>" for p in C["bio"])
        + f'<ul class="contact">{links}</ul>'
        f'<h2>News</h2><ul class="news">{"".join(news_html(n) for n in C["news"])}</ul>'
        "</section>"
    )


def authors_html(s):
    return e(s).replace("...", "…").replace("Gohar N", "<b>Gohar N</b>")


def paper_html(p):
    doi, cite, year = p.get("doi", ""), p.get("cite", ""), p.get("year", "")
    preprint = p.get("doi_label") == "Preprint"
    title = e(p["title"])
    if doi and not preprint:
        title = link(f"https://doi.org/{doi}", title)
    where = f'<i>{e(p["journal"])}</i>'
    if cite.startswith("Accepted"):
        where += f", accepted {year}."
    elif cite[:1].isdigit():
        where += f" {year};{e(cite)}."
    else:
        where += f" {year}, {e(cite[:1].lower() + cite[1:])}." if cite else f" {year}."
    role = p.get("role") or ("First author" if p["authors"].startswith("Gohar N") else "")
    if role:
        where += f" {e(role)}."
    pmid, pmcid = PMID.get(doi.lower(), (None, None))
    more = []
    if preprint:
        more.append(link(f"https://doi.org/{doi}", "Preprint"))
    elif doi:
        more.append(link(f"https://doi.org/{doi}", "Article"))
    if pmid:
        more.append(link(f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/", "PubMed"))
    if pmcid:
        more.append(link(f"https://pmc.ncbi.nlm.nih.gov/articles/{pmcid}/", "Free full text"))
    tail = f' <span class="more">{" ".join(more)}</span>' if more else ""
    return f'<li><p class="title">{title}</p><p>{authors_html(p["authors"])}</p><p>{where}{tail}</p></li>'


def publications_html():
    scholar, orcid = (next(s["url"] for s in C["socials"] if s["key"] == k) for k in ("scholar", "orcid"))
    lead = f'<p class="lead">Full records are on {link(scholar, "Google Scholar")} and {link(orcid, "ORCID")}.</p>'
    out = [lead]
    for g in PAPERS:
        for topic in g.get("topics", [None]):  # original research is split by topic
            items = [p for p in g["items"] if topic is None or p["topic"] == topic]
            note = f'<p class="lead">{e(g["note"])}</p>' if g.get("note") else ""
            out.append(f'<h2>{e(topic or g["label"])}</h2>{note}<ul class="papers">{"".join(paper_html(p) for p in items)}</ul>')
    return page("publications", "Publications", "".join(out))


def abstracts_html():
    years = OrderedDict()
    for a in sorted(ABSTRACTS, key=lambda a: a["year"], reverse=True):
        years.setdefault(a["year"], OrderedDict()).setdefault(a["meeting"], []).append(a)
    out = []
    for year, meetings in years.items():
        out.append(f"<h2>{e(year)}</h2>")
        for meeting, items in meetings.items():
            out.append(f'<h3>{e(meeting)}</h3><ul class="short">')
            for a in items:
                url = f'https://doi.org/{a["doi"]}' if a.get("doi") else a.get("url")
                tail = ". ".join(x for x in (a.get("venue"), a.get("role"), a.get("note")) if x)
                out.append(f'<li>{link(url, e(a["title"])) if url else e(a["title"])}.' + (f' <span class="more">{e(tail)}.</span>' if tail else "") + "</li>")
            out.append("</ul>")
    return page("abstracts", "Conference abstracts", "".join(out))


def entry_html(org, role, dates="", location="", bullets=(), detail=""):
    line = ", ".join(x for x in (role, location) if x)
    return (
        f'<div class="entry"><p class="when">{e(dates)}</p><div><h3>{e(org)}</h3><p>{e(line)}</p>'
        + (f"<p>{e(detail)}</p>" if detail else "")
        + (("<ul>" + "".join(f"<li>{e(b)}</li>" for b in bullets) + "</ul>") if bullets else "")
        + "</div></div>"
    )


def experience_html():
    out = [entry_html(x["org"], x["role"], x["dates"], x["location"], x["bullets"]) for x in C["experience"]]
    out.append("<h2>Education</h2>")
    out += [entry_html(x["org"], x["degree"], x["dates"], x["location"]) for x in C["education"]]
    out.append("<h2>Skills</h2><dl>" + "".join(f'<dt>{e(s["label"])}</dt><dd>{e(s["value"])}</dd>' for s in C["skills"]) + "</dl>")
    for s in C["software"]:
        links = " ".join(link(x["url"], e(x["label"])) for x in s["links"])
        out.append(f'<h2>Side project</h2><p><b>{e(s["name"])}</b>. {e(s["detail"])} <span class="more">{links}</span></p>')
    return page("experience", "Experience", "".join(out))


def activities_html():
    out = [entry_html(x["org"], x["role"], x["dates"], detail=x["detail"]) for x in C["service"]]
    out.append("<h2>Award</h2>" if len(C["awards"]) == 1 else "<h2>Awards</h2>")
    out += [entry_html(a["title"], a["org"], a["date"]) for a in C["awards"]]
    out.append("<h2>Medical college</h2>")
    out += [entry_html(x["org"], x["role"], x["dates"], detail=x["detail"]) for x in C["leadership"]]
    out.append(f'<p>{e(C["volunteering"])}</p><p>{e(C["college_prizes"])}</p>')
    return page("activities", "Activities and awards", "".join(out))


# ---------------------------------------------------------------- style
CSS = """
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;scrollbar-gutter:stable}
body{margin:0;background:#fff;color:#2b2f33;font:1.125rem/1.55 __FONT__}
header{max-width:1080px;margin:0 auto;padding:56px 24px 0;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:baseline;gap:10px 40px}
.name{font-size:1.75rem;font-weight:600;text-decoration:none}
.wrap{max-width:768px;margin:0 auto;padding-inline:24px}
.vh{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
a{color:inherit;text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:.16em;text-decoration-color:#8b939c}
a:hover{text-decoration-color:currentColor}
:focus-visible{outline:2px solid currentColor;outline-offset:3px}
h1:focus{outline:none}
h1,h2,h3{line-height:1.25;font-weight:600;margin:0}
h1{font-size:2rem}
h2{font-size:1.375rem;margin:2.4em 0 .7em}
h3{font-size:1.125rem}
p{margin:0 0 .9em}
ul{margin:0;padding:0;list-style:none}
img{display:block;width:100%;height:auto}
b{font-weight:600}
.skip{position:absolute;left:-999px;top:8px;background:#fff;padding:6px 10px}
.skip:focus{left:16px}

nav{display:flex;flex-wrap:wrap;gap:4px 28px}
nav a{text-decoration-color:transparent;text-decoration-thickness:2px;text-underline-offset:.35em}
nav a[aria-current]{text-decoration-color:currentColor}
.view{padding-block:72px 88px;scroll-margin-top:140px}
.lead{max-width:40em;color:#525a63}
.role,.when,.more{color:#525a63}

.intro{display:grid;grid-template-columns:230px minmax(0,1fr);gap:0 40px;align-items:center}
.role{margin:0;font-size:1.25rem}
.role b{color:#2b2f33}
.contact{display:flex;flex-wrap:wrap;gap:4px 24px;margin-top:1.4em}
.news li{display:grid;grid-template-columns:5.2em 1fr;margin-bottom:.6em}

.papers li{max-width:44em;margin-bottom:1.35em}
.papers p{margin:0}
.papers .title{font-weight:600;line-height:1.4}
.papers .title a{text-decoration-color:transparent}
.papers .title a:hover{text-decoration-color:currentColor}
.papers p + p{font-size:1.0625rem;color:#525a63}
.papers b{color:#2b2f33}
.more a{margin-left:.5em}
#abstracts h3{margin:1.7em 0 .6em}
#abstracts h2 + h3{margin-top:0}
.short li{max-width:44em;margin-bottom:.7em;line-height:1.45}
.short a{text-decoration-color:#a3aab2}
.short a:hover{text-decoration-color:currentColor}

.entry{display:grid;grid-template-columns:10.5em minmax(0,1fr);align-items:baseline;margin-bottom:1.6em}
h1 + .entry,h1 + .lead,h1 + h2{margin-top:1.6em}
.entry p{margin:0}
.entry ul{margin:.4em 0 0;padding-left:1.1em;list-style:disc}
.entry li{margin-bottom:.25em}
#activities > .entry:has(> .when:empty){display:block}
dl{display:grid;grid-template-columns:10.5em minmax(0,1fr);gap:.5em 0;margin:0}
dt{color:#525a63}
dd{margin:0}
#activities > p,#experience > p{max-width:40em}
footer{padding-block:0 56px;font-size:1rem;color:#525a63}

.js .view{display:none}
@media (max-width:700px){
  body{font-size:1.0625rem}
  header{padding:28px 20px 0;flex-direction:column}
  nav{gap:4px 18px}
  .wrap{padding-inline:20px}
  .view{padding-block:36px 56px}
  .intro,.entry,dl{grid-template-columns:minmax(0,1fr)}
  .intro img{width:170px;margin-bottom:20px}
  dl{gap:0}dd{margin-bottom:.8em}
}
@media print{header,.skip{display:none}.js .view{display:block!important}}
""".replace("__FONT__", FONT)

ROUTES = ["home"] + [p[0] for p in PAGES]
CSS += ",".join(f'.js[data-route="{r}"] #{r}' for r in ROUTES) + '{display:block}\n'

EARLY_JS = (  # picks the page before anything is drawn
    "var R=" + json.dumps(ROUTES) + ",M=" + json.dumps(MOVED) + ";"
    "function route(){var h=location.hash.replace(/^#\\/?/,'').replace(/\\/.*$/,'');h=M[h]||h;return R.indexOf(h)<0?'home':h}"
    "document.documentElement.className='js';document.documentElement.setAttribute('data-route',route());"
)
JS = """
(function(){
  var root=document.documentElement,name=__NAME__,titles=__TITLES__,first=true;
  function show(){
    var r=route();
    root.setAttribute('data-route',r);
    document.title=titles[r]?titles[r]+' · '+name:name;
    document.querySelectorAll('nav a').forEach(function(a){
      if(a.getAttribute('data-route')===r)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
    });
    if(!first){window.scrollTo(0,0);document.querySelector('#'+r+' h1').focus({preventScroll:true})}
    first=false;
  }
  document.querySelector('.skip').addEventListener('click',function(ev){ev.preventDefault();var h=document.querySelector('#'+route()+' h1');h.focus();h.scrollIntoView()});
  window.addEventListener('hashchange',show);
  show();
})();
""".replace("__NAME__", json.dumps(C["name"])).replace("__TITLES__", json.dumps({p[0]: p[2] for p in PAGES}))

# ---------------------------------------------------------------- output
description = f'{C["name"]}, {C["credentials"]}, is a postdoctoral fellow at Yale School of Medicine. He studies cardiovascular and metabolic disease using large patient databases.'
photo = SITE_URL + "/assets/najam-gohar.jpg"
jsonld = {
    "@context": "https://schema.org", "@type": "Person", "name": C["name"], "honorificSuffix": C["credentials"],
    "jobTitle": "Postdoctoral Fellow", "email": f'mailto:{C["email"]}',
    "affiliation": {"@type": "Organization", "name": C["institution"]},
    "sameAs": [s["url"] for s in C["socials"] if s["key"] != "email"], "url": SITE_URL + "/", "image": photo,
}
head = (
    f'<title>{e(C["name"])}</title>\n<script>{EARLY_JS}</script>\n<meta name="description" content="{e(description)}">\n'
    f'<meta property="og:title" content="{e(C["name"])}">\n<meta property="og:description" content="{e(description)}">\n'
    f'<meta property="og:type" content="profile">\n<meta property="og:url" content="{SITE_URL}/">\n<meta property="og:image" content="{photo}">\n'
    f'<link rel="canonical" href="{SITE_URL}/">\n'
    + (f'<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n<link rel="stylesheet" href="{e(FONT_CSS)}">\n' if FONT_CSS else "")
    + f'<style>{CSS}</style>\n<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>\n'
)
body = (
    '<a class="skip" href="#main">Skip to content</a>\n' + nav_html() + '\n<main id="main">\n'
    + "\n".join([home_html(), publications_html(), abstracts_html(), experience_html(), activities_html()])
    + f'\n</main>\n<footer class="wrap">Last updated {e(C["updated"])}</footer>\n<script>{JS}</script>\n'
)
full = (
    '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    '<link rel="icon" href="/favicon.ico" sizes="16x16 32x32 48x48">\n<link rel="icon" href="/assets/icon-192.png" type="image/png" sizes="192x192">\n'
    '<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">\n' + head + "</head>\n<body>\n" + body + "</body>\n</html>\n"
)
for name, text in (("index.html", full), ("artifact.html", head + body)):
    with open(os.path.join(ROOT, name), "w", encoding="utf-8") as f:
        f.write(text)
print("Built index.html:", {k: len(g["items"]) for k, g in GROUPS.items()})
