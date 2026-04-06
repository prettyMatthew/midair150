from pathlib import Path
import click
from flask import Flask
from flask_login import current_user
from werkzeug.middleware.proxy_fix import ProxyFix
from .config import Config
from .extensions import admin, db, limiter, login_manager, migrate, socketio
from .admin_views import init_admin
from .models import BADGE_DEFINITIONS, Badge, MISSION_DEFINITIONS, Mission, Notification, User
from .utils import ensure_upload_dirs

def create_app():
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    migrate.init_app(app, db)
    limiter.init_app(app)
    socketio.init_app(app, message_queue=app.config.get("SOCKETIO_MESSAGE_QUEUE"), cors_allowed_origins="*")
    admin.init_app(app)
    init_admin(admin)

    with app.app_context():
        ensure_upload_dirs()

    from .blueprints.auth import bp as auth_bp
    from .blueprints.main import bp as main_bp
    from .blueprints.videos import bp as videos_bp
    from .blueprints.admin_bp import bp as admin_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(videos_bp)
    app.register_blueprint(admin_bp)

    from . import socket_events  # noqa

    @app.context_processor
    def inject_globals():
        unread_count = 0
        if getattr(current_user, "is_authenticated", False):
            unread_count = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
        return {"current_user": current_user, "unread_notifications": unread_count}

    @app.get('/healthz')
    def healthz():
        return {'ok': True, 'storage': app.config.get('STORAGE_BACKEND')}, 200

    @app.cli.command("init-db")
    def init_db_command():
        db.create_all()
        print("Database initialized.")

    @app.cli.command("seed")
    def seed():
        for title, description, xp in MISSION_DEFINITIONS:
            if not Mission.query.filter_by(title=title).first():
                db.session.add(Mission(title=title, description=description, xp_reward=xp))
        for code, title, description in BADGE_DEFINITIONS:
            if not Badge.query.filter_by(code=code).first():
                db.session.add(Badge(code=code, title=title, description=description))
        db.session.commit()
        print("Seed complete.")

    @app.cli.command("create-admin")
    @click.option("--username", prompt=True)
    @click.option("--email", prompt=True)
    @click.option("--password", prompt=True, hide_input=True, confirmation_prompt=True)
    def create_admin(username, email, password):
        user = User.query.filter_by(email=email).first() or User.query.filter_by(username=username).first()
        if user:
            user.is_admin = True
            user.username = username
            user.email = email
            user.set_password(password)
        else:
            user = User(username=username, email=email, is_admin=True)
            user.set_password(password)
            db.session.add(user)
        db.session.commit()
        print("Admin ready.")

    return app

from .extensions import socketio
