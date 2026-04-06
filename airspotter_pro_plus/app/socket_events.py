from flask import request
from flask_login import current_user
from flask_socketio import emit, join_room, leave_room
from .extensions import socketio, db
from .models import AirportChat, CrewChat

@socketio.on("join_airport")
def join_airport(data):
    code = (data.get("airport") or "").upper().strip()
    if not code:
        return
    join_room(f"airport:{code}")
    emit("system", {"message": f"Joined {code}"})

@socketio.on("airport_message")
def airport_message(data):
    if not current_user.is_authenticated:
        emit("system", {"message": "Log in to use chat."})
        return
    code = (data.get("airport") or "").upper().strip()
    body = (data.get("body") or "").strip()
    if not code or not body:
        return
    row = AirportChat(airport=code, user_id=current_user.id, body=body)
    db.session.add(row)
    current_user.xp += 2
    db.session.commit()
    emit("airport_message", {
        "airport": code,
        "user": current_user.username,
        "body": body,
        "created_at": row.created_at.isoformat()
    }, room=f"airport:{code}")

@socketio.on("join_crew")
def join_crew(data):
    crew_id = data.get("crew_id")
    if crew_id:
        join_room(f"crew:{crew_id}")

@socketio.on("crew_message")
def crew_message(data):
    if not current_user.is_authenticated:
        emit("system", {"message": "Log in to use chat."})
        return
    crew_id = data.get("crew_id")
    body = (data.get("body") or "").strip()
    if not crew_id or not body:
        return
    row = CrewChat(crew_id=int(crew_id), user_id=current_user.id, body=body)
    db.session.add(row)
    db.session.commit()
    emit("crew_message", {
        "crew_id": int(crew_id),
        "user": current_user.username,
        "body": body,
        "created_at": row.created_at.isoformat()
    }, room=f"crew:{crew_id}")
