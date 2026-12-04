"""Render the static EPRG catalogue from the same records as the ReDIF export."""
from datetime import date
from html import escape
from pathlib import Path
from xml.etree import ElementTree as ET

BASE = "https://econpolrg.github.io/eprg-repec/"
INSTITUTION = "Economics and Politics Research Group (EPRG), University of Brasília"
# Record-specific fallbacks when the deposit omits its manuscript language.
LANGUAGE_FALLBACK = dict.fromkeys(("23484998", "23484449", "23537234", "23484849", "23541645"), "en")
LANGUAGE_FALLBACK["24323016"] = "pt"
HISTORICAL_LANGUAGES = {(10, 2013): "pt", (104, 2021): "pt", (114, 2024): "en"}


def paper_path(number, year):
    return f"papers/{number}-{year}.html"


def paper_language(record):
    meta = record.get("metadata", {})
    for value in meta.get("languages") or [meta.get("language")]:
        code = value.get("id") if isinstance(value, dict) else value
        if code:
            return {"eng": "en", "por": "pt", "spa": "es"}.get(code, code)
    return LANGUAGE_FALLBACK.get(str(record.get("id")), "")


def document(title, body, head=""):
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | EPRG Working Papers</title>
{head}
<style>
body {{ max-width: 48rem; margin: 3rem auto; padding: 0 1.25rem; color: #172f37; font: 1.1rem/1.6 system-ui,sans-serif }}
h1,h2 {{ line-height: 1.2 }} h1 {{ font-family: Georgia,serif }} a {{ color: #075566 }}
.button {{ display: inline-block; background: #075566; color: white; padding: .65rem 1rem; border-radius: .3rem }}
li {{ margin-bottom: .6rem }}
</style></head><body><main>{body}</main></body></html>
"""


def render_paper(template, record, authors, number, year):
    fields = dict(line.split(": ", 1) for line in template.splitlines() if ": " in line)
    title = fields["Title"]
    url = BASE + paper_path(number, year)
    published = fields.get("Creation-Date", "")
    doi = fields.get("DOI", "")
    language = paper_language(record) or HISTORICAL_LANGUAGES.get((number, year), "")
    if not record:
        # The historical catalogue stores these personal names in display order.
        historical_authors = []
        for _, name, oid in authors:
            given, _, family = name.rpartition(" ")
            citation = f"{family}, {given}" if given else name
            historical_authors.append((citation, name, oid))
        authors = historical_authors
    tags = [("title", title), *(("author", citation) for citation, _, _ in authors),
            ("publication_date", date.fromisoformat(published).strftime("%Y/%m/%d") if published else ""),
            ("technical_report_institution", INSTITUTION), ("technical_report_number", fields["Number"]),
            ("doi", doi), ("abstract_html_url", url), ("language", language)]
    head = "\n".join(f'<meta name="citation_{key}" content="{escape(value)}">' for key, value in tags if value)
    head += f'\n<link rel="canonical" href="{url}">'
    byline = ", ".join(escape(name) + (f' <a href="https://orcid.org/{escape(oid)}">ORCID</a>' if oid else "")
                       for _, name, oid in authors)
    body = f'<nav><a href="../index.html">EPRG Working Papers</a></nav><p>{escape(INSTITUTION)}</p>'
    body += f'<p>Working Paper {number}/{year}' + (f' · <time>{escape(published)}</time>' if published else '') + '</p>'
    body += f'<h1>{escape(title)}</h1><p>{byline}</p>'
    if doi:
        body += f'<p>DOI <a href="https://doi.org/{escape(doi)}">{escape(doi)}</a></p>'
    if fields.get("Abstract"):
        body += f'<h2>Abstract</h2><p>{escape(fields["Abstract"])}</p>'
    elif record:
        body += '<p>An abstract is unavailable in the catalogue metadata.</p>'
    if doi and fields.get("File-URL"):
        body += f'<p><a class="button" href="https://doi.org/{escape(doi)}">Access Full Text PDF on Zenodo</a></p>'
    elif not record:
        body += '<p>The full text is unavailable in the series archive.</p>'
    return title, document(title, body, head)


def write_site(pages, root=Path(".")):
    (root / "papers").mkdir(exist_ok=True)
    rows = []
    urls = [BASE]
    for number, year in sorted(pages, key=lambda key: (key[1], key[0]), reverse=True):
        title, page = pages[number, year]
        path = paper_path(number, year)
        (root / path).write_text(page, encoding="utf-8")
        rows.append(f'<li>{number}/{year} · <a href="{path}">{escape(title)}</a></li>')
        urls.append(BASE + path)
    body = ('<h1>EPRG Working Papers</h1><p>' + escape(INSTITUTION) + '</p>'
            '<nav><a href="https://econpolrg.com/working-papers/">EPRG catalogue</a> · '
            '<a href="RePEc/gvn/">RePEc archive</a></nav><ul>\n' + "\n".join(rows) + '</ul>')
    (root / "index.html").write_text(document("Working paper series", body), encoding="utf-8")
    sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for url in urls:
        ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = url
    ET.indent(sitemap)
    ET.ElementTree(sitemap).write(root / "sitemap.xml", encoding="utf-8", xml_declaration=True)
    (root / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n", encoding="utf-8")
