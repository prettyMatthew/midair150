from __future__ import annotations
from datetime import datetime
from flask_login import UserMixin
from sqlalchemy import UniqueConstraint
from .extensions import db, login_manager
from werkzeug.security import generate_password_hash, check_password_hash

crew_members = db.Table(
    "crew_members",
    db.Column("crew_id", db.Integer, db.ForeignKey("crews.id"), primary_key=True),
    db.Column("user_id", db.Integer, db.ForeignKey("users.id"), primary_key=True),
    db.Column("role", db.String(32), default="member"),
    db.Column("joined_at", db.DateTime, default=datetime.utcnow),
)

class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    bio = db.Column(db.Text, default="")
    home_airport = db.Column(db.String(16), default="")
    avatar = db.Column(db.String(255), default="")
    xp = db.Column(db.Integer, default=0)
    is_admin = db.Column(db.Boolean, default=False)
    is_active_user = db.Column(db.Boolean, default=True)
    suspension_reason = db.Column(db.Text, default="")
    suspended_at = db.Column(db.DateTime)
    email_verified_at = db.Column(db.DateTime)
    verification_sent_at = db.Column(db.DateTime)
    videos = db.relationship("Video", back_populates="user", cascade="all, delete-orphan")
    micro_posts = db.relationship("MicroPost", back_populates="user", cascade="all, delete-orphan")
    sent_messages = db.relationship("DM", foreign_keys="DM.sender_id", back_populates="sender")
    received_messages = db.relationship("DM", foreign_keys="DM.recipient_id", back_populates="recipient")
    notifications = db.relationship("Notification", foreign_keys="Notification.user_id", back_populates="user", cascade="all, delete-orphan")
    actor_notifications = db.relationship("Notification", foreign_keys="Notification.actor_id")

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def level(self):
        return max(1, self.xp // 100 + 1)

    @property
    def is_verified(self):
        return self.email_verified_at is not None

    @property
    def is_active(self):
        return bool(self.is_active_user)

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

class Video(TimestampMixin, db.Model):
    __tablename__ = "videos"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, default="")
    airport = db.Column(db.String(16), nullable=False, index=True)
    runway = db.Column(db.String(32), default="")
    aircraft_type = db.Column(db.String(64), default="", index=True)
    airline = db.Column(db.String(64), default="", index=True)
    registration = db.Column(db.String(64), default="")
    livery = db.Column(db.String(64), default="")
    spotting_time = db.Column(db.String(64), default="")
    slow_motion = db.Column(db.Boolean, default=False)
    landing_highlight = db.Column(db.Boolean, default=False)
    engine_sound_highlight = db.Column(db.Boolean, default=False)
    rarity = db.Column(db.String(32), default="Common")
    tags = db.Column(db.Text, default="")
    filename = db.Column(db.String(1024), nullable=False)
    thumbnail = db.Column(db.String(1024), default="")
    views = db.Column(db.Integer, default=0)
    user = db.relationship("User", back_populates="videos")
    likes = db.relationship("VideoLike", back_populates="video", cascade="all, delete-orphan")
    comments = db.relationship("VideoComment", back_populates="video", cascade="all, delete-orphan")
    reports = db.relationship("Report", back_populates="video", cascade="all, delete-orphan")

    @property
    def likes_count(self):
        return len(self.likes)

    @property
    def comments_count(self):
        return len(self.comments)

class VideoLike(db.Model):
    __tablename__ = "video_likes"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey("videos.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    video = db.relationship("Video", back_populates="likes")
    __table_args__ = (UniqueConstraint("user_id", "video_id", name="uq_video_like"),)

class VideoComment(TimestampMixin, db.Model):
    __tablename__ = "video_comments"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey("videos.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    user = db.relationship("User")
    video = db.relationship("Video", back_populates="comments")

class AirportChat(TimestampMixin, db.Model):
    __tablename__ = "airport_chats"
    id = db.Column(db.Integer, primary_key=True)
    airport = db.Column(db.String(16), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    user = db.relationship("User")

class MicroPost(TimestampMixin, db.Model):
    __tablename__ = "micro_posts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    airport = db.Column(db.String(16), default="")
    likes = db.Column(db.Integer, default=0)
    user = db.relationship("User", back_populates="micro_posts")
    comments = db.relationship("MicroComment", back_populates="post", cascade="all, delete-orphan")

class MicroComment(TimestampMixin, db.Model):
    __tablename__ = "micro_comments"
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("micro_posts.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    post = db.relationship("MicroPost", back_populates="comments")
    user = db.relationship("User")

class DM(TimestampMixin, db.Model):
    __tablename__ = "dms"
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    sender = db.relationship("User", foreign_keys=[sender_id], back_populates="sent_messages")
    recipient = db.relationship("User", foreign_keys=[recipient_id], back_populates="received_messages")

class Crew(TimestampMixin, db.Model):
    __tablename__ = "crews"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    owner = db.relationship("User")
    members = db.relationship("User", secondary=crew_members, backref="crews")
    chats = db.relationship("CrewChat", back_populates="crew", cascade="all, delete-orphan")

class CrewChat(TimestampMixin, db.Model):
    __tablename__ = "crew_chats"
    id = db.Column(db.Integer, primary_key=True)
    crew_id = db.Column(db.Integer, db.ForeignKey("crews.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    crew = db.relationship("Crew", back_populates="chats")
    user = db.relationship("User")

class Mission(db.Model):
    __tablename__ = "missions"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=False)
    xp_reward = db.Column(db.Integer, default=0)

class MissionProgress(db.Model):
    __tablename__ = "mission_progress"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    mission_id = db.Column(db.Integer, db.ForeignKey("missions.id"), nullable=False)
    completed = db.Column(db.Boolean, default=False)
    completed_at = db.Column(db.DateTime)
    user = db.relationship("User")
    mission = db.relationship("Mission")
    __table_args__ = (UniqueConstraint("user_id", "mission_id", name="uq_user_mission"),)

class SpottingPoint(TimestampMixin, db.Model):
    __tablename__ = "spotting_points"
    id = db.Column(db.Integer, primary_key=True)
    airport = db.Column(db.String(16), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(120), nullable=False)
    location_note = db.Column(db.Text, nullable=False)
    best_time = db.Column(db.String(120), default="")
    runway_view = db.Column(db.String(120), default="")
    tips = db.Column(db.Text, default="")
    user = db.relationship("User")

class SoundLibrary(TimestampMixin, db.Model):
    __tablename__ = "sound_library"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    aircraft_type = db.Column(db.String(64), nullable=False)
    engine_type = db.Column(db.String(120), default="")
    note = db.Column(db.Text, default="")
    audio_file = db.Column(db.String(1024), default="")
    user = db.relationship("User")

class CalendarEvent(TimestampMixin, db.Model):
    __tablename__ = "calendar_events"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    title = db.Column(db.String(255), nullable=False)
    airport = db.Column(db.String(16), default="")
    aircraft_type = db.Column(db.String(64), default="")
    starts_at = db.Column(db.DateTime, nullable=False)
    ends_at = db.Column(db.DateTime)
    note = db.Column(db.Text, default="")
    user = db.relationship("User")

class Badge(db.Model):
    __tablename__ = "badges"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), unique=True, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    description = db.Column(db.Text, nullable=False)

class UserBadge(TimestampMixin, db.Model):
    __tablename__ = "user_badges"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    badge_id = db.Column(db.Integer, db.ForeignKey("badges.id"), nullable=False)
    user = db.relationship("User")
    badge = db.relationship("Badge")
    __table_args__ = (UniqueConstraint("user_id", "badge_id", name="uq_user_badge"),)

class Report(TimestampMixin, db.Model):
    __tablename__ = "reports"
    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    video_id = db.Column(db.Integer, db.ForeignKey("videos.id"), nullable=False)
    reason = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(32), default="open")
    reporter = db.relationship("User")
    video = db.relationship("Video", back_populates="reports")

class Notification(TimestampMixin, db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    kind = db.Column(db.String(64), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    body = db.Column(db.Text, default="")
    target_url = db.Column(db.String(512), default="")
    is_read = db.Column(db.Boolean, default=False, index=True)
    user = db.relationship("User", foreign_keys=[user_id], back_populates="notifications")
    actor = db.relationship("User", foreign_keys=[actor_id])

RARITY_MAP = {
    "A380": "Rare", "B747": "Rare", "B748": "Rare", "CONCORDE": "Ultra Rare", "AN225": "Ultra Rare",
    "SPECIAL": "Ultra Rare", "RETRO": "Ultra Rare", "STAR ALLIANCE": "Rare", "SKYTEAM": "Rare",
    "ONEWORLD": "Rare", "A340": "Rare", "MD11": "Rare", "B757": "Rare"
}

MISSION_DEFINITIONS = [
    ("Daily Triple", "Upload 3 videos in one day", 60),
    ("New Airport", "Upload from a new airport", 100),
    ("Rare Hunter", "Upload a Rare or Ultra Rare aircraft", 120),
    ("Sound Collector", "Add an engine sound entry", 40),
    ("Crew Player", "Join or create a crew", 30),
]

BADGE_DEFINITIONS = [
    ("first_upload", "First Upload", "Uploaded your first spotting video"),
    ("rare_hunter", "Rare Hunter", "Captured a Rare or Ultra Rare aircraft"),
    ("socializer", "Tower Chatter", "Posted in airport chat"),
    ("crew_up", "Crew Up", "Joined a crew"),
    ("collector", "Collection Starter", "Added 5 unique aircraft types"),
]
