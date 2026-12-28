import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from build_site import main, KEY

ARTICLE = '<html lang="en"><head><title>Test</title><meta name="description" content="A &amp; B"></head><body><article><header class="article-header"><h1>Test &amp; title</h1><time datetime="2026-12-27">Date</time></header></article></body></html>'

class DiscoveryTests(unittest.TestCase):
    def test_new_article_and_private_exclusion(self):
        with tempfile.TemporaryDirectory() as d:
            site = Path(d); blogs = site / "blogs"; blogs.mkdir()
            (blogs / "index.html").write_text('<html><head></head><body><div class="nav-links"></div><section class="blog-grid"></section></body></html>')
            (blogs / "new.html").write_text(ARTICLE)
            (blogs / "hidden.html").write_text(ARTICLE.replace('<head>', '<head><meta name="robots" content="noindex">'))
            (blogs / "drafts").mkdir()
            (blogs / "drafts" / "test.html").write_text(ARTICLE)
            private = site / "trip-expenses"; private.mkdir()
            (private / "index.html").write_text(ARTICLE)
            main(site)
            for name in ("sitemap.xml", "feed.xml", "llms.txt", "blogs/index.html"):
                content = (site / name).read_text()
                self.assertIn("new.html", content)
                for hidden in ("hidden.html", "drafts/", "trip-expenses"):
                    self.assertNotIn(hidden, content)
            article = (blogs / "new.html").read_text()
            self.assertIn("BlogPosting", article)
            self.assertIn("rel=\"canonical\"", article)
            self.assertIn("site-byline", article)
            self.assertEqual((site / (KEY+".txt")).read_text().strip(), KEY)
            ET.parse(site / "feed.xml")
            ET.parse(site / "sitemap.xml")
            main(site)
            self.assertEqual((blogs / "new.html").read_text().count("BlogPosting"), 1)
            self.assertEqual((blogs / "new.html").read_text().count("site-byline"), 1)
            (blogs / "new.html").unlink()
            main(site)
            self.assertNotIn("new.html", (site / "sitemap.xml").read_text())

if __name__ == "__main__":
    unittest.main()
