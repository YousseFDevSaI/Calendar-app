from flask import Blueprint, request, jsonify, render_template
from models.db_connection import get_facility_db_connection, get_db_connection
from datetime import datetime

reservations_bp = Blueprint('reservations', __name__)
reservationspage_bp = Blueprint('create_reservation', __name__, template_folder='templates')

@reservations_bp.route('/building_codes', methods=['GET'])
def get_building_codes():
    """Fetch unique building codes."""
    query = "SELECT DISTINCT BUILDING_CODE FROM ROOM"
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(query)
        
        building_codes = [row.BUILDING_CODE for row in cursor.fetchall()]
        
        conn.close()
        return jsonify(building_codes)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@reservations_bp.route('/rooms', methods=['GET'])
def get_rooms():
    query = "SELECT DISTINCT ROOM_ID, MAX_OCCUPANCY, BUILDING_CODE FROM ROOM"
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(query)
        
        rooms = [
            {"room_id": row.ROOM_ID, "max_occupancy": row.MAX_OCCUPANCY, "building_code": row.BUILDING_CODE}
            for row in cursor.fetchall()
        ]
        
        conn.close()
        return jsonify(rooms)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@reservations_bp.route('/reservations', methods=['POST'])
def create_reservation():
    data = request.json
    start_datetime = datetime.strptime(data["start_datetime"], "%Y-%m-%dT%H:%M").strftime("%Y-%m-%d %H:%M:%S")
    end_datetime = datetime.strptime(data["end_datetime"], "%Y-%m-%dT%H:%M").strftime("%Y-%m-%d %H:%M:%S")
    
    query = """
        INSERT INTO reservations (room_id, building_code, start_datetime, end_datetime, title, instructor, reserved_by_email)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    params = (
        data["room_id"], data["building_code"], start_datetime, end_datetime,
        data["title"], data["instructor"], data["reserved_by_email"]
    )

    try:
        conn = get_facility_db_connection()
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        conn.close()
        return jsonify({"message": "Reservation created successfully"})
    except Exception as e:
        return jsonify({"error": f"Error creating reservation: {str(e)}"}), 500

@reservations_bp.route('/delete_event', methods=['POST'])
def delete_event():
    event_id = request.args.get('event_id')  # Get event_id from query parameters
    if not event_id:
        return jsonify({"error": "Missing event_id parameter"}), 400

    try:
        conn = get_facility_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE reservations SET isdeleted = 1 WHERE id = ?", (event_id,))
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "Event deleted successfully"}), 200
    except Exception as e:
        return jsonify({"success": False, "error": f"Failed to delete event: {str(e)}"}), 500

@reservations_bp.route('/available_rooms_slots', methods=['POST'])
def get_available_rooms_slots():
    data = request.json
    building_code = data.get("building_code")
    start_datetime = data.get("start_datetime")
    end_datetime = data.get("end_datetime")

    # Validate inputs
    if not start_datetime or not end_datetime:
        return jsonify({"error": "Start and end datetime are required."}), 400

    try:
        # Parse start and end datetimes
        start_dt = datetime.strptime(start_datetime, "%Y-%m-%dT%H:%M")
        end_dt = datetime.strptime(end_datetime, "%Y-%m-%dT%H:%M")
    except ValueError as e:
        return jsonify({"error": f"Invalid date format: {e}"}), 400    

    try:
        # Fetch all rooms in the specified building
        all_rooms_query = """
            SELECT DISTINCT ROOM_ID 
            FROM ROOM 
            WHERE BUILDING_CODE = ?
        """
        conn_all_rooms = get_db_connection()
        cursor_all_rooms = conn_all_rooms.cursor()
        cursor_all_rooms.execute(all_rooms_query, (building_code,))
        all_rooms = {row.ROOM_ID for row in cursor_all_rooms.fetchall()}
        conn_all_rooms.close()

        # Open connections for checking booked rooms
        conn_facility = get_facility_db_connection()
        conn_pcdb = get_db_connection()
        cursor_facility = conn_facility.cursor()
        cursor_pcdb = conn_pcdb.cursor()

        # Query for booked rooms in the Facility database
        facility_query = """
        SELECT room_id 
        FROM reservations
        WHERE building_code = ? 
          AND start_datetime < ? 
          AND end_datetime > ?
        """
        cursor_facility.execute(facility_query, (building_code, end_dt, start_dt))
        booked_facility_rooms = {row.room_id for row in cursor_facility.fetchall()}
        
        # Query for booked rooms in the PCDB_PROD database
        pcdb_query = """
        SELECT DISTINCT r.ROOM_ID 
        FROM ROOM r
        LEFT JOIN CALENDAR c ON r.ROOM_ID = c.ROOM_ID
            AND c.BUILDING_CODE = ?
            AND (c.START_TIME < ? AND c.END_TIME > ?)
        WHERE c.ROOM_ID IS NOT NULL
        """
        cursor_pcdb.execute(pcdb_query, (building_code, end_dt, start_dt))
        booked_pcdb_rooms = {row.ROOM_ID for row in cursor_pcdb.fetchall()}

        # Combine booked rooms from both databases
        booked_rooms = booked_facility_rooms.union(booked_pcdb_rooms)

        # Calculate available rooms
        available_rooms = all_rooms - booked_rooms

        # Close database connections
        conn_facility.close()
        conn_pcdb.close()

        return jsonify({"available_rooms": list(available_rooms)})

    except Exception as e:
        return jsonify({"error": f"Error fetching available rooms: {str(e)}"}), 500

@reservationspage_bp.route('/')  # Add a path here (e.g., '/')
def create_reservation_page():
    return render_template('create_reservation.html')