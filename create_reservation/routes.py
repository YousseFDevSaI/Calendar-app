
from flask import Blueprint, request, jsonify, render_template, session
from datetime import datetime

create_reservation_bp = Blueprint('create_reservation', __name__, template_folder='templates')
@create_reservation_bp.route('/')  # Add a path here (e.g., '/')
def create_reservation_page():
    user_name = session.get('user_name', 'Guest')
    user_email = session.get('user_email', 'guest@example.com')
    return render_template('create_reservation.html', user_name=user_name, user_email=user_email)
def create_reservation_page():
    return render_template('create_reservation.html')
