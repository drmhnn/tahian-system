"""Temporary pages for screens that are built in later phases.
They exist so the sidebar links work and the role permissions can be tested.
Each one is replaced by a real module in Phase 2 or Phase 3."""
from flask import Blueprint, render_template

from security import roles_required

PAGES = [
    # (blueprint name, url, title, who may open it, phase)
    ("orders", "/orders", "Orders", ("owner", "staff"), "Phase 2"),
    ("kanban", "/production", "Production Kanban", ("owner", "staff"), "Phase 2"),
    ("customers", "/customers", "Customers", ("owner", "staff"), "Phase 2"),
    ("inventory", "/inventory", "Inventory", ("owner", "staff"), "Phase 2"),
    ("reports", "/reports", "Reports", ("owner",), "Phase 3"),
    ("tailors", "/tailors", "Manage Tailors", ("owner",), "Phase 2"),
]


def make_blueprint(name, url, title, roles, phase):
    bp = Blueprint(name, __name__)

    @bp.route(url)
    @roles_required(*roles)
    def index():
        return render_template("coming_soon.html", title=title, phase=phase)

    return bp


blueprints = [make_blueprint(*page) for page in PAGES]
