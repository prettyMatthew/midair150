from collections import Counter
from datetime import datetime
from flask import Blueprint, jsonify, redirect, render_template, request, url_for, current_app
from flask_login import current_user, login_required
from sqlalchemy import func, or_
from ..extensions import db
from ..models import (
    AirportChat, Badge, CalendarEvent, Crew, DM, MicroPost, Mission, MissionProgress,
    Notification, SoundLibrary, SpottingPoint, User, UserBadge, Video
)
from ..utils import create_notification, media_url, verified_required

bp = Blueprint("main", __name__)

@bp.route("/")
def index():
    latest_videos = Video.query.order_by(Video.created_at.desc()).limit(12).all()
    popular_videos = Video.query.outerjoin(Video.likes).group_by(Video.id).order_by(func.count().desc(), Video.views.desc()).limit(8).all()
    recommended = Video.query.order_by(Video.views.desc(), Video.created_at.desc()).limit(8).all()
    latest_posts = MicroPost.query.order_by(MicroPost.created_at.desc()).limit(10).all()
    return render_template("index.html", latest_videos=latest_videos, popular_videos=popular_videos, recommended=recommended, latest_posts=latest_posts)

@bp.route("/airports/<code>", methods=["GET", "POST"])
def airport(code):
    code = code.upper()
    videos = Video.query.filter_by(airport=code).order_by(Video.created_at.desc()).all()
    chats = AirportChat.query.filter_by(airport=code).order_by(AirportChat.created_at.desc()).limit(50).all()
    stats = {
        "today_uploads": Video.query.filter(Video.airport == code, func.date(Video.created_at) == datetime.utcnow().date()).count(),
        "active_chatters": db.session.query(func.count(func.distinct(AirportChat.user_id))).filter(AirportChat.airport == code).scalar() or 0,
        "total_videos": len(videos),
    }
    return render_template("airport.html", code=code, videos=videos, chats=chats, stats=stats)

@bp.route("/profile/<username>")
def profile(username):
    user = User.query.filter_by(username=username).first_or_404()
    videos = Video.query.filter_by(user_id=user.id).order_by(Video.created_at.desc()).all()
    badges = UserBadge.query.filter_by(user_id=user.id).all()
    return render_template("profile.html", profile_user=user, videos=videos, badges=badges)

@bp.route("/notifications")
@login_required
def notifications():
    rows = Notification.query.filter_by(user_id=current_user.id).order_by(Notification.created_at.desc()).limit(100).all()
    return render_template("notifications.html", notifications=rows)

@bp.route("/notifications/read-all", methods=["POST"])
@login_required
def notifications_read_all():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return redirect(url_for("main.notifications"))

@bp.route("/notifications/<int:notification_id>/read", methods=["POST"])
@login_required
def notifications_read(notification_id):
    row = Notification.query.get_or_404(notification_id)
    if row.user_id != current_user.id:
        return redirect(url_for("main.notifications"))
    row.is_read = True
    db.session.commit()
    return redirect(row.target_url or url_for("main.notifications"))

@bp.route("/stats")
@login_required
def stats():
    videos = Video.query.filter_by(user_id=current_user.id).all()
    aircraft_counter = Counter([v.aircraft_type or "Unknown" for v in videos])
    airport_counter = Counter([v.airport or "Unknown" for v in videos])
    airline_counter = Counter([v.airline or "Unknown" for v in videos])
    return render_template("stats.html", videos=videos, aircraft_counter=aircraft_counter, airport_counter=airport_counter, airline_counter=airline_counter)

@bp.route("/missions")
@login_required
def missions():
    rows = Mission.query.order_by(Mission.id.asc()).all()
    progress = {m.mission_id: m for m in MissionProgress.query.filter_by(user_id=current_user.id).all()}
    return render_template("missions.html", missions=rows, progress=progress)

@bp.route("/rarity")
def rarity():
    rare = Video.query.filter(Video.rarity.in_(["Rare", "Ultra Rare"])).order_by(Video.created_at.desc()).all()
    return render_template("rarity.html", videos=rare)

@bp.route("/points", methods=["GET", "POST"])
@login_required
@verified_required
def points():
    if request.method == "POST":
        point = SpottingPoint(
            airport=request.form.get("airport", "").upper().strip(),
            user_id=current_user.id,
            title=request.form.get("title", "").strip(),
            location_note=request.form.get("location_note", "").strip(),
            best_time=request.form.get("best_time", "").strip(),
            runway_view=request.form.get("runway_view", "").strip(),
            tips=request.form.get("tips", "").strip(),
        )
        db.session.add(point)
        db.session.commit()
        return redirect(url_for("main.points"))
    rows = SpottingPoint.query.order_by(SpottingPoint.created_at.desc()).all()
    return render_template("points.html", rows=rows)

@bp.route("/sounds", methods=["GET", "POST"])
@login_required
@verified_required
def sounds():
    from ..utils import save_uploaded_file
    if request.method == "POST":
        audio = request.files.get("audio_file")
        file_path = save_uploaded_file(audio, "sounds", current_app.config["ALLOWED_AUDIO_EXTENSIONS"]) if audio and audio.filename else ""
        row = SoundLibrary(
            user_id=current_user.id,
            aircraft_type=request.form.get("aircraft_type", "").strip(),
            engine_type=request.form.get("engine_type", "").strip(),
            note=request.form.get("note", "").strip(),
            audio_file=file_path,
        )
        current_user.xp += 10
        db.session.add(row)
        db.session.commit()
        return redirect(url_for("main.sounds"))
    rows = SoundLibrary.query.order_by(SoundLibrary.created_at.desc()).all()
    return render_template("sounds.html", rows=rows, media_url=media_url)

@bp.route("/crews", methods=["GET", "POST"])
@login_required
@verified_required
def crews():
    if request.method == "POST":
        crew = Crew(name=request.form.get("name", "").strip(), description=request.form.get("description", "").strip(), owner_id=current_user.id)
        db.session.add(crew)
        db.session.flush()
        crew.members.append(current_user)
        current_user.xp += 20
        db.session.commit()
        return redirect(url_for("main.crew_detail", crew_id=crew.id))
    rows = Crew.query.order_by(Crew.created_at.desc()).all()
    return render_template("crews.html", crews=rows)

@bp.route("/crews/<int:crew_id>", methods=["GET", "POST"])
@login_required
@verified_required
def crew_detail(crew_id):
    crew = Crew.query.get_or_404(crew_id)
    if request.method == "POST":
        if current_user not in crew.members:
            crew.members.append(current_user)
            current_user.xp += 10
            db.session.commit()
        return redirect(url_for("main.crew_detail", crew_id=crew_id))
    return render_template("crew_detail.html", crew=crew)

@bp.route("/calendar", methods=["GET", "POST"])
@login_required
@verified_required
def calendar():
    if request.method == "POST":
        starts_at = datetime.fromisoformat(request.form.get("starts_at"))
        ends_raw = request.form.get("ends_at")
        ends_at = datetime.fromisoformat(ends_raw) if ends_raw else None
        event = CalendarEvent(
            user_id=current_user.id,
            title=request.form.get("title", "").strip(),
            airport=request.form.get("airport", "").upper().strip(),
            aircraft_type=request.form.get("aircraft_type", "").strip(),
            starts_at=starts_at,
            ends_at=ends_at,
            note=request.form.get("note", "").strip(),
        )
        db.session.add(event)
        db.session.commit()
        return redirect(url_for("main.calendar"))
    events = CalendarEvent.query.order_by(CalendarEvent.starts_at.asc()).all()
    return render_template("calendar.html", events=events)

@bp.route("/catalog")
@login_required
@verified_required
def catalog():
    aircraft = db.session.query(Video.aircraft_type, func.count(Video.id)).filter(Video.aircraft_type != "").group_by(Video.aircraft_type).order_by(func.count(Video.id).desc()).all()
    airlines = db.session.query(Video.airline, func.count(Video.id)).filter(Video.airline != "").group_by(Video.airline).order_by(func.count(Video.id).desc()).all()
    liveries = db.session.query(Video.livery, func.count(Video.id)).filter(Video.livery != "").group_by(Video.livery).order_by(func.count(Video.id).desc()).all()
    return render_template("catalog.html", aircraft=aircraft, airlines=airlines, liveries=liveries)

@bp.route("/social", methods=["GET", "POST"])
@login_required
@verified_required
def social():
    if request.method == "POST":
        row = MicroPost(user_id=current_user.id, body=request.form.get("body", "").strip(), airport=request.form.get("airport", "").upper().strip())
        db.session.add(row)
        current_user.xp += 3
        db.session.commit()
        return redirect(url_for("main.social"))
    posts = MicroPost.query.order_by(MicroPost.created_at.desc()).all()
    return render_template("social.html", posts=posts)

@bp.route("/social/<int:post_id>/edit", methods=["POST"])
@login_required
@verified_required
def social_edit(post_id):
    post = MicroPost.query.get_or_404(post_id)
    if post.user_id != current_user.id and not current_user.is_admin:
        return redirect(url_for("main.social"))
    post.body = request.form.get("body", post.body).strip()
    post.airport = request.form.get("airport", post.airport).upper().strip()
    db.session.commit()
    return redirect(url_for("main.social"))

@bp.route("/social/<int:post_id>/delete", methods=["POST"])
@login_required
@verified_required
def social_delete(post_id):
    post = MicroPost.query.get_or_404(post_id)
    if post.user_id != current_user.id and not current_user.is_admin:
        return redirect(url_for("main.social"))
    db.session.delete(post)
    db.session.commit()
    return redirect(url_for("main.social"))

@bp.route("/messages", methods=["GET", "POST"])
@login_required
@verified_required
def messages():
    if request.method == "POST":
        recipient = User.query.filter_by(username=request.form.get("recipient", "").strip()).first()
        body = request.form.get("body", "").strip()
        if recipient and body:
            dm = DM(sender_id=current_user.id, recipient_id=recipient.id, body=body)
            db.session.add(dm)
            create_notification(recipient.id, "dm", f"New DM from {current_user.username}", body[:120], url_for("main.messages"), actor_id=current_user.id)
            db.session.commit()
        return redirect(url_for("main.messages"))
    inbox = DM.query.filter((DM.sender_id == current_user.id) | (DM.recipient_id == current_user.id)).order_by(DM.created_at.desc()).all()
    return render_template("messages.html", inbox=inbox)

@bp.route("/search")
def search():
    q = request.args.get("q", "").strip()
    videos = []
    if q:
        like = f"%{q}%"
        videos = Video.query.filter(or_(Video.title.ilike(like), Video.airport.ilike(like), Video.aircraft_type.ilike(like), Video.airline.ilike(like), Video.registration.ilike(like))).all()
    return render_template("search.html", q=q, videos=videos)

@bp.route("/leaderboard")
def leaderboard():
    users = User.query.order_by(User.xp.desc(), User.created_at.asc()).limit(100).all()
    return render_template("leaderboard.html", users=users)

@bp.route("/api/recommendations")
@login_required
def recommendations():
    home_airport = current_user.home_airport or ""
    qs = Video.query
    if home_airport:
        qs = qs.filter(Video.airport != home_airport)
    items = qs.order_by(Video.views.desc(), Video.created_at.desc()).limit(12).all()
    return jsonify([{"id": x.id, "title": x.title, "airport": x.airport, "aircraft_type": x.aircraft_type} for x in items])

@bp.route("/api/aircraft-detect")
def aircraft_detect():
    filename = request.args.get("filename", "").lower()
    guess = "Unknown"
    for token in ["a380", "b747", "b738", "b737", "a321", "a320", "b787", "a350"]:
        if token in filename:
            guess = token.upper()
            break
    return jsonify({"guess": guess})
