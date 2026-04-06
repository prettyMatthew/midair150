from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_socketio import SocketIO
from flask_admin import Admin
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()
socketio = SocketIO(async_mode="eventlet", cors_allowed_origins="*")
admin = Admin(name="AirSpotter Admin")
limiter = Limiter(key_func=get_remote_address, default_limits=["300 per hour", "60 per minute"])
