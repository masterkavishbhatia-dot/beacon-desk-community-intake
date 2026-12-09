from html.parser import HTMLParser
from pathlib import Path


HTML_PATH = Path(__file__).parents[1] / "app" / "static" / "index.html"


class MarkupAudit(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids = []
        self.labels = set()
        self.controls = []
        self.images_missing_alt = 0
        self.external_scripts = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "label" and attrs.get("for"):
            self.labels.add(attrs["for"])
        if tag in {"input", "select", "textarea"}:
            if attrs.get("type") != "hidden":
                self.controls.append((attrs.get("id"), attrs.get("aria-label")))
        if tag == "img" and not attrs.get("alt"):
            self.images_missing_alt += 1
        if tag == "script" and attrs.get("src", "").startswith("http"):
            self.external_scripts.append(attrs["src"])


def test_interactive_controls_have_unique_ids_and_accessible_names():
    parser = MarkupAudit()
    parser.feed(HTML_PATH.read_text(encoding="utf-8"))

    assert len(parser.ids) == len(set(parser.ids)), "HTML contains duplicate IDs"
    unlabeled = [
        control_id
        for control_id, aria_label in parser.controls
        if control_id not in parser.labels and not aria_label
    ]
    assert unlabeled == []
    assert parser.images_missing_alt == 0
    assert parser.external_scripts == []


def test_page_includes_search_and_social_metadata():
    html = HTML_PATH.read_text(encoding="utf-8")

    assert '<meta name="description"' in html
    assert '<link rel="canonical"' in html
    assert '<meta property="og:title"' in html
    assert '<meta property="og:image"' in html
    assert '<meta name="twitter:card"' in html
    assert '"@type": "WebApplication"' in html
