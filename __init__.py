from flask import Flask
from config import Config
from events.routes import events_bp
from reservations.routes import reservations_bp, reservationspage_bp
from models.db_connection import get_db_connection, get_facility_db_connection
from authlib.integrations.flask_client import OAuth


def create_app():
    app = Flask(__name__)
    app.config.from_object('config.Config')


    # Initialize database connections
    get_facility_db_connection(app)
    get_db_connection(app)

    # Register blueprints
    app.register_blueprint(events_bp, url_prefix='/events')
    app.register_blueprint(reservations_bp, url_prefix='/reservations')
    app.register_blueprint(reservationspage_bp, url_prefix='/create_reservation')

    return app