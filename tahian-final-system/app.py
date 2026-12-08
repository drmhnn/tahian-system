"""TahiAN: creates the Flask application. Start it with  python app.py  (local computer only, debug mode)."""
import os
from datetime import timedelta

from flask import Flask, current_app, g, render_template, request, url_for
from werkzeug.exceptions import HTTPException

import db
import helpers
import security
from config import Config
from icons import fill_icons
from views import auth, customers, dashboard, inventory, kanban, orders, reports, search, tailor_work, tailors


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    app.config.update(test_config or {})
    if not app.config["SECRET_KEY"] or not app.config["DATABASE_URL"]:
        raise RuntimeError("SECRET_KEY and DATABASE_URL must be set. Copy .env.example to .env and fill it in.")
    if not app.config["APP_BASE_URL"].startswith(("http://", "https://")):
        raise RuntimeError("APP_BASE_URL must start with http:// or https:// (for example http://192.168.1.20:5000).")
    app.permanent_session_lifetime = timedelta(hours=app.config["SESSION_HOURS"])

    app.teardown_appcontext(db.close_db)
    app.before_request(security.load_logged_in_user)
    app.before_request(security.check_csrf)
    for module in (auth, dashboard, tailor_work, customers, orders, kanban, tailors, inventory, reports, search):
        app.register_blueprint(module.bp)

    app.jinja_env.filters.update(peso=helpers.peso, short_date=helpers.short_date, initials=helpers.initials,
                                 inches=helpers.inches, cust_id=helpers.cust_id)
    app.jinja_env.globals.update(csrf_token=security.csrf_token, stage_labels=helpers.STAGE_LABELS, payment_kinds=helpers.PAYMENT_KIND_LABELS,
                                 format_mobile=helpers.format_mobile, static_url=static_url)

    @app.context_processor
    def layout_data():
        role = g.user["role"] if g.get("user") else None
        return {"nav_items": [item for item in helpers.NAV_ITEMS if role in item["roles"]],
                "demo_date": helpers.business_today() if app.config["DEMO_DATE"] else None}

    @app.after_request
    def finish_response(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"     # private pages are not kept by the browser after sign-out
        if response.mimetype == "text/html" and not response.direct_passthrough:
            response.set_data(fill_icons(response.get_data(as_text=True)))
        return response

    @app.errorhandler(HTTPException)
    def show_http_error(error):
        return render_template("error.html", code=error.code, message=error.description), error.code

    @app.errorhandler(Exception)
    def show_server_error(error):
        app.logger.exception("Unhandled error")      # the details stay in the server log, never on screen
        return render_template("error.html", code=500, message="Something went wrong on our side."), 500

    return app


def static_url(filename):
    """Link to a static file with its change time, so browsers download it again after it changes."""
    path = os.path.join(current_app.static_folder, filename)
    version = int(os.path.getmtime(path)) if os.path.exists(path) else 0
    return url_for("static", filename=filename, v=version)


if __name__ == "__main__":
    create_app().run(debug=True)
