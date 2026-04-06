from flask import redirect, url_for
from flask_admin.contrib.sqla import ModelView
from flask_login import current_user
from .extensions import db
from .models import User, Video, MicroPost, Report, Crew, SpottingPoint, SoundLibrary, CalendarEvent

class SecureModelView(ModelView):
    can_view_details = True
    page_size = 50
    def is_accessible(self):
        return current_user.is_authenticated and current_user.is_admin
    def inaccessible_callback(self, name, **kwargs):
        return redirect(url_for("auth.login"))

def init_admin(admin):
    admin.add_view(SecureModelView(User, db.session))
    admin.add_view(SecureModelView(Video, db.session))
    admin.add_view(SecureModelView(MicroPost, db.session))
    admin.add_view(SecureModelView(Report, db.session))
    admin.add_view(SecureModelView(Crew, db.session))
    admin.add_view(SecureModelView(SpottingPoint, db.session))
    admin.add_view(SecureModelView(SoundLibrary, db.session))
    admin.add_view(SecureModelView(CalendarEvent, db.session))
