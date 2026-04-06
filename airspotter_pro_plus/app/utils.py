from __future__ import annotations
from datetime import datetime
from functools import wraps
from pathlib import Path
from uuid import uuid4
import posixpath
import boto3
from flask import abort, current_app, flash, redirect, url_for
from flask_login import current_user
from werkzeug.utils import secure_filename
from itsdangerous import URLSafeTimedSerializer
from .extensions import db
from .models import Badge, Mission, MissionProgress, Notification, RARITY_MAP, UserBadge, Video


def ensure_upload_dirs():
    root = Path(current_app.config["UPLOAD_ROOT"])
    for sub in ("videos", "thumbs", "sounds", "avatars"):
        (root / sub).mkdir(parents=True, exist_ok=True)


def allowed(filename: str, allowed_set) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_set


def _s3_client():
    return boto3.client(
        "s3",
        region_name=current_app.config.get("S3_REGION") or None,
        endpoint_url=current_app.config.get("S3_ENDPOINT_URL") or None,
        aws_access_key_id=current_app.config.get("S3_ACCESS_KEY_ID") or None,
        aws_secret_access_key=current_app.config.get("S3_SECRET_ACCESS_KEY") or None,
    )


def _public_s3_url(key: str) -> str:
    base = (current_app.config.get("S3_PUBLIC_BASE_URL") or "").rstrip("/")
    if base:
        return f"{base}/{key}"
    endpoint = (current_app.config.get("S3_ENDPOINT_URL") or "").rstrip("/")
    bucket = current_app.config.get("S3_BUCKET")
    if endpoint and bucket:
        return f"{endpoint}/{bucket}/{key}"
    return key


def save_uploaded_file(file_storage, folder: str, allowed_set):
    if not file_storage or not file_storage.filename:
        return ""
    if not allowed(file_storage.filename, allowed_set):
        abort(400, f"Invalid file type for {file_storage.filename}")
    suffix = file_storage.filename.rsplit(".", 1)[1].lower()
    name = secure_filename(file_storage.filename.rsplit(".", 1)[0])[:80]
    final_name = f"{name}-{uuid4().hex[:10]}.{suffix}"
    if current_app.config.get("STORAGE_BACKEND") == "s3":
        key = posixpath.join(folder, final_name)
        extra = {}
        if folder == "videos":
            extra["ContentType"] = file_storage.mimetype or "video/mp4"
        elif folder in {"thumbs", "avatars"}:
            extra["ContentType"] = file_storage.mimetype or "image/jpeg"
        elif folder == "sounds":
            extra["ContentType"] = file_storage.mimetype or "audio/mpeg"
        _s3_client().upload_fileobj(file_storage.stream, current_app.config["S3_BUCKET"], key, ExtraArgs=extra or None)
        return _public_s3_url(key)
    dest = Path(current_app.config["UPLOAD_ROOT"]) / folder / final_name
    file_storage.save(dest)
    return f"uploads/{folder}/{final_name}"


def delete_uploaded_file(path: str):
    if not path:
        return
    try:
        if current_app.config.get("STORAGE_BACKEND") == "s3":
            key = path
            public_base = (current_app.config.get("S3_PUBLIC_BASE_URL") or "").rstrip("/")
            endpoint = (current_app.config.get("S3_ENDPOINT_URL") or "").rstrip("/")
            bucket = current_app.config.get("S3_BUCKET", "")
            if public_base and path.startswith(public_base + "/"):
                key = path[len(public_base) + 1:]
            elif endpoint and bucket and path.startswith(f"{endpoint}/{bucket}/"):
                key = path[len(f"{endpoint}/{bucket}/"):]
            _s3_client().delete_object(Bucket=bucket, Key=key)
            return
        if path.startswith("uploads/"):
            file_path = Path(current_app.config["UPLOAD_ROOT"]).parent / path
            if file_path.exists():
                file_path.unlink()
    except Exception:
        current_app.logger.exception("Failed to delete uploaded file: %s", path)


def media_url(path: str) -> str:
    if not path:
        return ""
    if path.startswith("http://") or path.startswith("https://"):
        return path
    return url_for("static", filename=path)


def auto_title(airline: str, aircraft_type: str, airport: str, runway: str) -> str:
    left = " ".join(x for x in [airline.strip(), aircraft_type.strip()] if x)
    if not left:
        left = "Unknown Aircraft"
    right = f"{airport.strip().upper()} {runway.strip()}".strip()
    return f"{left} Landing at {right}".strip() if right else left


def determine_rarity(aircraft_type: str, livery: str) -> str:
    text = f"{aircraft_type} {livery}".upper()
    for key, value in RARITY_MAP.items():
        if key in text:
            return value
    return "Common"


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return func(*args, **kwargs)
    return wrapper


def award_badge(user, code: str):
    badge = Badge.query.filter_by(code=code).first()
    if badge and not UserBadge.query.filter_by(user_id=user.id, badge_id=badge.id).first():
        db.session.add(UserBadge(user_id=user.id, badge_id=badge.id))


def mission_complete(user, title: str):
    mission = Mission.query.filter_by(title=title).first()
    if not mission:
        return
    mp = MissionProgress.query.filter_by(user_id=user.id, mission_id=mission.id).first()
    if not mp:
        mp = MissionProgress(user_id=user.id, mission_id=mission.id, completed=False)
        db.session.add(mp)
    if not mp.completed:
        mp.completed = True
        mp.completed_at = datetime.utcnow()
        user.xp += mission.xp_reward


def recalc_user_achievements(user):
    video_count = Video.query.filter_by(user_id=user.id).count()
    if video_count >= 1:
        award_badge(user, "first_upload")
    rare_count = Video.query.filter(Video.user_id == user.id, Video.rarity.in_(["Rare", "Ultra Rare"])).count()
    if rare_count >= 1:
        award_badge(user, "rare_hunter")
        mission_complete(user, "Rare Hunter")
    aircraft_unique = db.session.query(Video.aircraft_type).filter(Video.user_id == user.id).distinct().count()
    if aircraft_unique >= 5:
        award_badge(user, "collector")


def create_notification(user_id: int, kind: str, title: str, body: str = "", target_url: str = "", actor_id: int | None = None):
    db.session.add(Notification(user_id=user_id, actor_id=actor_id, kind=kind, title=title[:160], body=body[:2000], target_url=target_url[:512]))


def verification_serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="email-verify")


def verified_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        return fn(*args, **kwargs)
    return wrapper
