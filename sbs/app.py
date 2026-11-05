"""Smart Billing System with AI-Based Features.

Application factory. Blueprints mirror the subsystem decomposition in
Section 3.3: authentication, billing, catalog/inventory, reporting & AI,
and administration.
"""
import os
import sqlite3
from datetime import datetime

from flask import Flask, jsonify, render_template, session

from db import close_db, init_db, execute, now, query
from helpers import money


def create_app():
    app = Flask(__name__, instance_relative_config=False)
    app.config.update(
        SECRET_KEY=os.environ.get("SBS_SECRET", "smart-billing-mesob-2026"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        JSON_SORT_KEYS=False,
    )
    app.teardown_appcontext(close_db)
    init_db()

    from auth import bp as auth_bp
    from views_billing import bp as billing_bp
    from views_catalog import bp as catalog_bp
    from views_reports import bp as reports_bp
    from views_admin import bp as admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(billing_bp)
    app.register_blueprint(catalog_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(admin_bp)

    @app.context_processor
    def inject_globals():
        from helpers import cart_count, get_setting

        return {
            "store_name": get_setting("store_name", "Mesob Supermarket"),
            "currency": get_setting("currency", "ETB"),
            "cart_count": cart_count(),
            "current_user": {
                "id": session.get("user_id"),
                "name": session.get("full_name"),
                "role": session.get("role"),
                "username": session.get("username"),
            },
            "money": money,
            "year": datetime.now().year,
            "ROLE_LABEL": {
                "admin": "Administrator",
                "manager": "Manager",
                "cashier": "Cashier",
                "customer": "Customer",
            },
        }

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403,
                               message="Your role does not permit this action.",
                               hint="Contact the system administrator if you need access."), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404,
                               message="The page you requested was not found.",
                               hint="Use the navigation menu to continue."), 404

    @app.route("/health")
    def health():
        return jsonify(status="ok", time=now())

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=False)
