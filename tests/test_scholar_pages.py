import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree

from scripts import scholar_pages as site
from scripts import sync_wordpress as wp
from datetime import date


class AbstractPageTests(unittest.TestCase):
    def test_full_record_links_and_markup(self):
        template = ("Title: A & B\nNumber: 126/2026\nCreation-Date: 2026-11-18\n"
                    "Abstract: Text <example>.\nDOI: 10.5281/zenodo.123\nFile-URL: https://zenodo.org/example")
        record = {"metadata": {"languages": [{"id": "por"}]}}
        authors = [("Silva, Ana", "Ana Silva", "0000-0001-8178-0878"), ("Souza, Luís", "Luís Souza", None)]
        page = site.render_paper(template, record, authors, 126, 2026)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            site.write_site({(126, 2026): page}, root)
            path = "papers/126-2026.html"
            html = (root / path).read_text(encoding="utf-8")
            for key, value in (("language", "pt"), ("abstract_html_url", site.BASE + path),
                               ("publication_date", "2026/11/18"), ("author", "Silva, Ana")):
                self.assertIn(f'name="citation_{key}" content="{value}"', html)
            self.assertEqual(html.count('name="citation_author"'), 2)
            self.assertIn("Text &lt;example&gt;.", html)
            self.assertIn('href="https://doi.org/10.5281/zenodo.123"', html)
            self.assertNotIn("citation_pdf_url", html)
            self.assertIn(path, (root / "index.html").read_text(encoding="utf-8"))
            self.assertEqual([n.text for n in ElementTree.parse(root / "sitemap.xml").iterfind(".//{*}loc")],
                             [site.BASE, site.BASE + path])

    def test_retargets_existing_wordpress_title_only_and_is_idempotent(self):
        paper = wp.Paper(126, 2026, "A & B", ("A Silva",), date(2026, 11, 18), "https://zenodo.org/old")
        old = '<!-- wp:table {} --><table><tbody>' + wp.make_row(paper) + '</tbody></table><!-- /wp:table -->'
        paper = replace(paper, abstract_url=site.BASE + "papers/126-2026.html")
        papers = {paper.identity: paper}
        revised, additions = wp.merge_into_page(old, papers)
        self.assertEqual(revised, old.replace(paper.pdf_url, paper.abstract_url))
        self.assertFalse(additions)
        self.assertEqual(wp.merge_into_page(revised, papers), (revised, []))
