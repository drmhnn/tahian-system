"""Temporary pages for screens that are built in later phases.
They exist so the sidebar links work and the role permissions can be tested.
Each one is replaced by a real module in Phase 2 or Phase 3."""
from flask import Blueprint, render_template

from security import roles_required

PAGES = [
    # (blueprint name, url, title, who may open it, phase)
    ("reports", "/reports", "Reports", ("owner",), "Phase 3"),
]


def make_blueprint(name, url, title, roles, phase):
    bp = Blueprint(name, __name__)

    @bp.route(url)
    @roles_required(*roles)
    def index():
        return render_template("coming_soon.html", title=title, phase=phase)

    return bp


blueprints = [make_blueprint(*page) for page in PAGES]
