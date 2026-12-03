"""TahiAN - creates the Flask application.

Run it (from the project folder, with the virtual environment active):
    flask --app app run --debug
"""
import os

from datetime import timedelta

from flask import Flask, current_app, g, render_template, request, url_for
from werkzeug.exceptions import HTTPException

import db
import helpers
import security
from icons import fill_icons
from config import Config
from views import auth, customers, dashboard, inventory, kanban, orders, reports, search, tailor_work, tailors


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if not app.config["SECRET_KEY"]:
        raise RuntimeError("SECRET_KEY is not set. Copy .env.example to .env and fill it in.")
    if not app.config["DATABASE_URL"]:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    if not app.config["APP_BASE_URL"].startswith(("http://", "https://")):
        raise RuntimeError("APP_BASE_URL must start with http:// or https:// (for example http://192.168.1.20:5000).")
    app.permanent_session_lifetime = timedelta(hours=app.config["SESSION_HOURS"])

    # Database connection is closed at the end of every request.
    app.teardown_appcontext(db.close_db)

    # Runs before each request, in this order: who is signed in, then CSRF check.
    app.before_request(security.load_logged_in_user)
    app.before_request(security.check_csrf)

    # Pages
    app.register_blueprint(auth.bp)
    app.register_blueprint(dashboard.bp)
    app.register_blueprint(tailor_work.bp)
    app.register_blueprint(customers.bp)
    app.register_blueprint(orders.bp)
    app.register_blueprint(kanban.bp)
    app.register_blueprint(tailors.bp)
    app.register_blueprint(inventory.bp)
    app.register_blueprint(reports.bp)
    app.register_blueprint(search.bp)

    # Things every template can use.
    app.jinja_env.filters["peso"] = helpers.peso
    app.jinja_env.filters["short_date"] = helpers.short_date
    app.jinja_env.filters["initials"] = helpers.initials
    app.jinja_env.filters["inches"] = helpers.inches
    app.jinja_env.filters["cust_id"] = helpers.cust_id
    app.jinja_env.globals["csrf_token"] = security.csrf_token
    app.jinja_env.globals["stage_labels"] = helpers.STAGE_LABELS
    app.jinja_env.globals["static_url"] = static_url

    @app.context_processor
    def layout_data():
        nav = helpers.nav_items_for(g.user["role"]) if g.get("user") else []
        return {"nav_items": nav, "demo_date": app.config["DEMO_DATE"]}

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.endpoint != "static":
            # Private pages must not be kept by the browser (Back after sign-out).
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.after_request
    def draw_icons_on_the_server(response):
        # Icons are drawn here, before the page is sent, so they are there at the first paint (see icons.py).
        if response.mimetype == "text/html" and not response.direct_passthrough:
            response.set_data(fill_icons(response.get_data(as_text=True)))
        return response

    # Friendly error pages. Real error details stay in the server log, never on screen.
    @app.errorhandler(HTTPException)
    def show_http_error(error):
        return render_template("error.html", code=error.code, message=error.description), error.code

    @app.errorhandler(Exception)
    def show_server_error(error):
        app.logger.exception("Unhandled error")
        return render_template("error.html", code=500, message="Something went wrong on our side."), 500

    return app


def static_url(filename):
    """Link to a static file with its change time, so browsers cache it safely."""
    path = os.path.join(current_app.static_folder, filename)
    version = int(os.path.getmtime(path)) if os.path.exists(path) else 0
    return url_for("static", filename=filename, v=version)

if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)
