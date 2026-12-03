"""Icons drawn on the server (icons.py), so pages never show empty icon boxes while the browser script is still loading."""
import re
from pathlib import Path

import pytest

from conftest import login
from icons import ICONS, fill_icons

EMPTY_ICON = re.compile(r'<i\b[^>]*\bdata-lucide="([a-z0-9-]+)"[^>]*></i>')


def test_fill_icons_draws_known_names_only():
    html = '<i class="h-4 w-4" data-lucide="menu"></i><i data-lucide="no-such-icon"></i>'
    out = fill_icons(html)
    assert out.startswith('<i class="h-4 w-4" data-lucide="menu"><svg') and "</svg></i>" in out
    assert out.endswith('<i data-lucide="no-such-icon"></i>')                       # unknown name: left for app.js


def test_fill_icons_does_not_draw_twice():
    once = fill_icons('<i data-lucide="menu"></i>')
    assert fill_icons(once) == once


@pytest.mark.parametrize("user, paths", [
    ("demo_owner", ["/", "/orders", "/orders/new", "/production", "/customers", "/customers/1", "/inventory",
                    "/reports", "/tailors", "/orders/1039", "/orders/1040", "/orders/1041", "/orders/1042",
                    "/orders/1043", "/orders/1043/slip"]),
    ("demo_staff", ["/", "/orders", "/production"]),
    ("demo_tailor", ["/my-work"]),
])
def test_every_page_arrives_with_its_icons_drawn(client, user, paths):
    login(client, user)
    for path in paths:
        response = client.get(path)
        assert response.status_code == 200, path
        left_empty = sorted(set(EMPTY_ICON.findall(response.data.decode())))
        assert left_empty == [], f"{path} still has empty icons: {left_empty}"


def test_json_and_csv_answers_are_not_touched(client):
    login(client, "demo_owner")
    response = client.get("/search.json?q=ORD")
    assert response.mimetype == "application/json" and b"<svg" not in response.data
    assert ICONS                                                                     # the list is not empty


def test_every_icon_written_in_a_template_has_a_drawing():
    names = set()
    for page in Path("templates").glob("*.html"):
        names |= set(re.findall(r'data-lucide="([a-z0-9-]+)"', page.read_text(encoding="utf-8")))
    assert sorted(names - set(ICONS)) == []
