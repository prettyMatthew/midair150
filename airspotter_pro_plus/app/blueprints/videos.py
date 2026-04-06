from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from ..extensions import db, limiter
from ..models import Report, Video, VideoComment, VideoLike
from ..utils import auto_title, create_notification, delete_uploaded_file, determine_rarity, media_url, recalc_user_achievements, save_uploaded_file, verified_required

bp = Blueprint("videos", __name__)

@bp.route("/upload", methods=["GET", "POST"])
@login_required
@verified_required
@limiter.limit("30 per hour")
def upload():
    if request.method == "POST":
        video_file = request.files.get("video")
        thumb_file = request.files.get("thumbnail")
        if not video_file or not video_file.filename:
            flash("A video file is required.")
            return redirect(url_for("videos.upload"))
        filename = save_uploaded_file(video_file, "videos", current_app.config["ALLOWED_VIDEO_EXTENSIONS"])
        thumbnail = save_uploaded_file(thumb_file, "thumbs", current_app.config["ALLOWED_IMAGE_EXTENSIONS"]) if thumb_file and thumb_file.filename else ""
        airline = request.form.get("airline", "").strip()
        aircraft_type = request.form.get("aircraft_type", "").strip()
        airport = request.form.get("airport", "").upper().strip()
        runway = request.form.get("runway", "").strip()
        title = request.form.get("title", "").strip() or auto_title(airline, aircraft_type, airport, runway)
        row = Video(
            user_id=current_user.id,
            title=title,
            description=request.form.get("description", "").strip(),
            airport=airport,
            runway=runway,
            aircraft_type=aircraft_type,
            airline=airline,
            registration=request.form.get("registration", "").strip(),
            livery=request.form.get("livery", "").strip(),
            spotting_time=request.form.get("spotting_time", "").strip(),
            slow_motion=bool(request.form.get("slow_motion")),
            landing_highlight=bool(request.form.get("landing_highlight")),
            engine_sound_highlight=bool(request.form.get("engine_sound_highlight")),
            rarity=determine_rarity(aircraft_type, request.form.get("livery", "")),
            tags=request.form.get("tags", "").strip(),
            filename=filename,
            thumbnail=thumbnail,
        )
        current_user.xp += 15
        db.session.add(row)
        db.session.flush()
        recalc_user_achievements(current_user)
        db.session.commit()
        flash("Upload complete.")
        return redirect(url_for("videos.detail", video_id=row.id))
    return render_template("upload.html")

@bp.route("/videos/<int:video_id>", methods=["GET", "POST"])
def detail(video_id):
    video = Video.query.get_or_404(video_id)
    if request.method == "POST":
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        body = request.form.get("body", "").strip()
        if body:
            comment = VideoComment(user_id=current_user.id, video_id=video.id, body=body)
            db.session.add(comment)
            if current_user.id != video.user_id:
                create_notification(video.user_id, "video_comment", f"{current_user.username} left a comment on your video", body[:120], url_for("videos.detail", video_id=video.id), actor_id=current_user.id)
            db.session.commit()
        return redirect(url_for("videos.detail", video_id=video.id))
    video.views += 1
    db.session.commit()
    user_liked = False
    if current_user.is_authenticated:
        user_liked = VideoLike.query.filter_by(video_id=video.id, user_id=current_user.id).first() is not None
    return render_template("video_detail.html", video=video, user_liked=user_liked, media_url=media_url)

@bp.route("/videos/<int:video_id>/edit", methods=["GET", "POST"])
@login_required
@verified_required
def edit(video_id):
    video = Video.query.get_or_404(video_id)
    if video.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    if request.method == "POST":
        for field in ["title", "description", "airport", "runway", "aircraft_type", "airline", "registration", "livery", "spotting_time", "tags"]:
            setattr(video, field, request.form.get(field, getattr(video, field, "")).strip())
        video.airport = video.airport.upper()
        video.rarity = determine_rarity(video.aircraft_type, video.livery)
        video.slow_motion = bool(request.form.get("slow_motion"))
        video.landing_highlight = bool(request.form.get("landing_highlight"))
        video.engine_sound_highlight = bool(request.form.get("engine_sound_highlight"))
        thumb_file = request.files.get("thumbnail")
        if thumb_file and thumb_file.filename:
            if video.thumbnail:
                delete_uploaded_file(video.thumbnail)
            video.thumbnail = save_uploaded_file(thumb_file, "thumbs", current_app.config["ALLOWED_IMAGE_EXTENSIONS"])
        db.session.commit()
        flash("Changes saved.")
        return redirect(url_for("videos.detail", video_id=video.id))
    return render_template("video_edit.html", video=video)

@bp.route("/videos/<int:video_id>/delete", methods=["POST"])
@login_required
@verified_required
def delete(video_id):
    video = Video.query.get_or_404(video_id)
    if video.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    delete_uploaded_file(video.filename)
    delete_uploaded_file(video.thumbnail)
    db.session.delete(video)
    db.session.commit()
    flash("Deleted successfully.")
    return redirect(url_for("main.index"))

@bp.route("/videos/<int:video_id>/like", methods=["POST"])
@login_required
@verified_required
def like(video_id):
    video = Video.query.get_or_404(video_id)
    existing = VideoLike.query.filter_by(video_id=video.id, user_id=current_user.id).first()
    if existing:
        db.session.delete(existing)
    else:
        db.session.add(VideoLike(video_id=video.id, user_id=current_user.id))
        current_user.xp += 1
        if current_user.id != video.user_id:
            create_notification(video.user_id, "video_like", f"{current_user.username} liked your video", video.title[:120], url_for("videos.detail", video_id=video.id), actor_id=current_user.id)
    db.session.commit()
    return redirect(url_for("videos.detail", video_id=video.id))

@bp.route("/videos/<int:video_id>/report", methods=["POST"])
@login_required
@verified_required
def report(video_id):
    video = Video.query.get_or_404(video_id)
    reason = request.form.get("reason", "").strip()
    if reason:
        db.session.add(Report(reporter_id=current_user.id, video_id=video.id, reason=reason))
        if video.user_id != current_user.id:
            create_notification(video.user_id, "report", "Your video has been reported", reason[:120], url_for("videos.detail", video_id=video.id), actor_id=current_user.id)
        db.session.commit()
        flash("Your report has been submitted.")
    return redirect(url_for("videos.detail", video_id=video.id))

@bp.route("/videos/<int:video_id>/comments/<int:comment_id>/edit", methods=["POST"])
@login_required
@verified_required
def comment_edit(video_id, comment_id):
    comment = VideoComment.query.get_or_404(comment_id)
    if comment.video_id != video_id:
        abort(404)
    if comment.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    body = request.form.get("body", "").strip()
    if body:
        comment.body = body
        db.session.commit()
        flash("Comment updated.")
    return redirect(url_for("videos.detail", video_id=video_id))

@bp.route("/videos/<int:video_id>/comments/<int:comment_id>/delete", methods=["POST"])
@login_required
@verified_required
def comment_delete(video_id, comment_id):
    comment = VideoComment.query.get_or_404(comment_id)
    if comment.video_id != video_id:
        abort(404)
    if comment.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(comment)
    db.session.commit()
    flash("Comment deleted.")
    return redirect(url_for("videos.detail", video_id=video_id))
