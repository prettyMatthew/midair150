from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from ..extensions import db, limiter
from ..models import User

bp = Blueprint("auth", __name__)

@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("10 per minute")
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()
        if not username or not email or not password:
            flash("Please fill in every field.")
            return redirect(url_for("auth.register"))
        if User.query.filter((User.username == username) | (User.email == email)).first():
            flash("An account with that username or email already exists.")
            return redirect(url_for("auth.register"))
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash("Account created. You can start using the platform right away.")
        return redirect(url_for("main.index"))
    return render_template("register.html")

@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("20 per minute")
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))
    if request.method == "POST":
        login_value = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        user = User.query.filter((User.email == login_value.lower()) | (User.username == login_value)).first()
        if not user or not user.check_password(password):
            flash("The login details are incorrect.")
            return redirect(url_for("auth.login"))
        if not user.is_active_user:
            flash(user.suspension_reason or "This account is suspended. Please contact an administrator.")
            return redirect(url_for("auth.login"))
        login_user(user)
        flash("You are now logged in.")
        return redirect(url_for("main.index"))
    return render_template("login.html")

@bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.")
    return redirect(url_for("main.index"))
