from pathlib import Path
from bs4 import BeautifulSoup


def test_navigation_is_keyboard_accessible_and_pages_exist():
    root = Path(__file__).resolve().parents[1]
    html = (root / 'docs/index.html').read_text(encoding='utf-8')
    page = BeautifulSoup(html, 'html.parser')
    for nav in page.select('.nav-item'):
        assert nav.name == 'button' and nav.get('type') == 'button'
        target = nav['onclick'].split("'")[1]
        assert page.select_one('#page-' + target) is not None
    assert page.select_one('#apiStatusDot') is not None
    assert page.select_one('#routing-scenario') is not None
    assert '[hidden] { display:none !important; }' in html
    assert ':focus-visible' in html
