import warnings

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_jwt_extended import JWTManager
from sqlalchemy import create_engine, text

from config import Config

db = SQLAlchemy()
jwt = JWTManager()

SQLITE_FALLBACK = "sqlite:///local_dev.db"


def _database_uri_with_postgres_fallback(app):
    """Si DATABASE_URL apunta a PostgreSQL pero el servicio no está, usar SQLite."""
    uri = app.config.get("SQLALCHEMY_DATABASE_URI") or SQLITE_FALLBACK
    if not uri.startswith("postgresql"):
        return uri
    try:
        engine = create_engine(uri, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return uri
    except Exception:
        warnings.warn(
            "No hay conexión a PostgreSQL; se usa SQLite (local_dev.db). "
            "Arranca el servicio PostgreSQL o quita DATABASE_URL del .env para forzar solo SQLite.",
            UserWarning,
            stacklevel=2,
        )
        return SQLITE_FALLBACK


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    app.config["SQLALCHEMY_DATABASE_URI"] = _database_uri_with_postgres_fallback(app)

    db.init_app(app)
    jwt.init_app(app)

    from app.routes.auth import bp as auth_bp
    from app.routes.products import bp as products_bp
    from app.routes.orders import bp as orders_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(products_bp, url_prefix="/api/products")
    app.register_blueprint(orders_bp, url_prefix="/api/orders")

    from app import models  # noqa: F401 — registra tablas en metadata

    with app.app_context():
        db.create_all()

    return app
