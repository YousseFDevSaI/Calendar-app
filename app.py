from flask import Flask, render_template, session, redirect, url_for, flash, jsonify
from werkzeug.middleware.proxy_fix import ProxyFix
from config import Config
from reservations.routes import reservations_bp
from events.routes import events_bp
from create_reservation.routes import create_reservation_bp
from authlib.integrations.flask_client import OAuth
from models import get_db_connection, get_facility_db_connection
import uuid
import logging

# Define the function for getting user info
def get_user_info(email):
    """Fetch user details from the database by email."""
    try:
        conn = get_facility_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT name, role, is_active FROM users WHERE email = ?", (email,))
        user_row = cursor.fetchone()
        conn.close()
        
        if user_row:
            return {
                'name': user_row[0],
                'role': user_row[1],
                'is_active': user_row[2]
            }
        return None
    except Exception as e:
        logging.error(f"Database error: {e}")
        return None

def create_app():
    # Initialize the Flask application
    app = Flask(__name__)
    
    # Load configuration from Config class
    app.config.from_object(Config)

    # Set up application secret key and preferred URL scheme
    app.secret_key = Config.SECRET_KEY
    app.config['PREFERRED_URL_SCHEME'] = 'https'

    # Apply ProxyFix for handling HTTPS in proxy servers
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    # OAuth setup
    oauth = OAuth(app)
    oauth.register(
        name='sso_provider',
        client_id="f9272bda-0c62-4659-b85b-9efbef3ec127",
        client_secret="YEL8Q~Ky-q.RKvfnzjsFyZr5R33pxp5Ka5~chbnI",
        authorize_url="https://login.microsoftonline.com/159d77ac-d095-413e-a321-88480be90067/oauth2/v2.0/authorize",
        access_token_url="https://login.microsoftonline.com/159d77ac-d095-413e-a321-88480be90067/oauth2/v2.0/token",
        client_kwargs={'scope': 'openid email profile'},
        server_metadata_url="https://login.microsoftonline.com/159d77ac-d095-413e-a321-88480be90067/v2.0/.well-known/openid-configuration"
    )

    # Registering blueprints
    app.register_blueprint(events_bp, url_prefix='/api')
    app.register_blueprint(reservations_bp, url_prefix='/api')
    app.register_blueprint(create_reservation_bp, url_prefix='/create_reservation')

    # Define routes within the create_app function
    @app.route('/')
    def index():
        # Check if the user is logged in
        if 'user' not in session: 
           return redirect(url_for('login'))
        
        # Retrieve the user name from the session
        user_name = session.get('user_name')
        user_type = session.get('user_role')
        
        return render_template('index.html', user_name=user_name, user_type=user_type)

    @app.route('/login', methods=['GET'])
    def login():
        try:
            nonce = str(uuid.uuid4())  # Generate a unique nonce
            session['nonce'] = nonce  # Store nonce in the session
            redirect_uri = url_for('callback', _external=True)
            return oauth.sso_provider.authorize_redirect(redirect_uri, nonce=nonce)
        except Exception as e:
            flash(f"Error during login: {str(e)}")
            return redirect(url_for('index'))

    @app.route('/callback')
    def callback():
        try:
            # Get the token from OAuth provider
            token = oauth.sso_provider.authorize_access_token()
            nonce = session.get('nonce')
            
            if not nonce:
                raise ValueError("Nonce missing from session. Unable to validate token.")

            # Parse the token and extract user information
            user_info = oauth.sso_provider.parse_id_token(token, nonce=nonce)
            email = user_info.get('email')  # Extract email to use for DB lookup

            # Retrieve user info from database and check access
            user_data = get_user_info(email)

            if not user_data:
                # User not found in the database
                flash("Access denied: User not found in the system.")
                return redirect(url_for('index'))

            # Check if the user is active
            if not user_data['is_active']:
                flash("Access denied: Your account is inactive.")
                return redirect(url_for('index'))

            # If the user is authorized, set session variables
            session['user'] = user_info
            session['user_name'] = user_data['name']
            session['user_role'] = user_data['role']
            session['user_email'] = email

            # Redirect to the main page if all checks pass
            return redirect(url_for('index'))

        except Exception as e:
            logging.error(f"Error during callback: {e}")
            return f"Error during callback: {e}", 500

    @app.route('/logout', methods=['GET', 'POST'])
    def logout():
        session.clear()
        flash("You have been successfully logged out.", "success")
        return redirect(url_for('index'))

    # Restricted route for role-based access
    @app.route('/restricted')
    def restricted():
        if 'user_role' not in session or session['user_role'] != 'admin':
            flash("Access denied: Insufficient permissions.")
            return redirect(url_for('index'))
        return "Restricted content for admin only."

    @app.route('/api/buildings')
    def get_buildings():
        try:
            conn = get_facility_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT building_code FROM rooms ORDER BY building_code")
            buildings = [row[0] for row in cursor.fetchall()]
            conn.close()
            return jsonify(buildings)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.route('/api/rooms/<building_code>')
    def get_rooms(building_code):
        try:
            conn = get_facility_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT room_id FROM rooms WHERE building_code = ? ORDER BY room_id", (building_code,))
            rooms = [row[0] for row in cursor.fetchall()]
            conn.close()
            return jsonify(rooms)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    # Error handling for 404
    @app.errorhandler(404)
    def page_not_found(e): 
        return render_template('404.html'), 404

    return app


# Run the application
if __name__ == "__main__":
    app = create_app()
    app.run(debug=True)