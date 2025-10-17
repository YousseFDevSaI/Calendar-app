from flask import Blueprint, request, jsonify
from models import get_db_connection, get_facility_db_connection  # Adjust if models import fails

# Define the blueprint
events_bp = Blueprint('events', __name__)

@events_bp.route('/events', methods=['POST'])
def get_events():
    filters = request.json
    rooms = filters.get("rooms", [])
    building_code = filters.get("building_code")
    start_date = filters.get("start_date")
    end_date = filters.get("end_date")
    college_code = filters.get("college")
    
    # Room filter and params setup
    if rooms:
        room_filter = "ROOM_ID IN ({})".format(','.join(['?' for _ in rooms]))
        params = rooms
    else:
        room_filter = "1=1"
        params = []

    # Extend params for building code and date filters
    params.extend([building_code, building_code, start_date, start_date, end_date, end_date])

    # Primary database query with aggregated instructor names for sections that match on all details
    # but have different instructor names, so that only one instance is returned with a
    # comma-separated list of instructors.
    primary_query = f"""
        SELECT SECTIONS.ACADEMIC_YEAR as Year, 
               SECTIONS.ACADEMIC_TERM as Term, 
               SECTIONS.ADDS as Adds, 
               SECTIONS.EVENT_LONG_NAME as Course, 
               ROOM_ID as Room, 
               BUILDING_CODE as Branch, 
               SECTIONS.ACADEMIC_SESSION as Session, 
               SECTIONS.EVENT_ID as CourseCode, 
               SECTIONS.SECTION as SectionID, 
               CAST(CALENDAR_DATE as DATE) as Date, 
               STRING_AGG(PEOPLE.FIRST_NAME + ' ' + PEOPLE.MIDDLE_NAME + ' ' + PEOPLE.LAST_NAME, ', ') as Instructor, 
               CAST(CALENDAR.START_TIME as time) as Stime, 
               CAST(CALENDAR.END_TIME as time) as Etime, 
               CALENDAR.DAY_OF_WEEK, 
               CALENDAR.MEETING_TYPE, 
               CALENDAR.CREATE_OPID, 
               CALENDAR.REVISION_OPID,
               SECTIONS.COLLEGE as college
         FROM CALENDAR 
        INNER JOIN CALENDARDETAIL ON CALENDAR.EVENT_KEY = CALENDARDETAIL.EVENT_KEY
        INNER JOIN SECTIONPER ON CALENDARDETAIL.ACADEMIC_YEAR = SECTIONPER.ACADEMIC_YEAR AND 
                                CALENDARDETAIL.ACADEMIC_TERM = SECTIONPER.ACADEMIC_TERM AND 
                                CALENDARDETAIL.ACADEMIC_SESSION = SECTIONPER.ACADEMIC_SESSION AND 
                                CALENDARDETAIL.EVENT_ID = SECTIONPER.EVENT_ID AND 
                                CALENDARDETAIL.SECTION = SECTIONPER.SECTION AND
                                CALENDARDETAIL.EVENT_SUB_TYPE = SECTIONPER.EVENT_SUB_TYPE
        INNER JOIN SECTIONS ON CALENDARDETAIL.ACADEMIC_YEAR = SECTIONS.ACADEMIC_YEAR AND 
                              CALENDARDETAIL.ACADEMIC_TERM = SECTIONS.ACADEMIC_TERM AND 
                              CALENDARDETAIL.EVENT_ID = SECTIONS.EVENT_ID AND 
                              CALENDARDETAIL.SECTION = SECTIONS.SECTION AND
                              CALENDARDETAIL.EVENT_SUB_TYPE = SECTIONS.EVENT_SUB_TYPE
        INNER JOIN PEOPLE ON SECTIONPER.PERSON_CODE_ID = PEOPLE.PEOPLE_CODE_ID
        WHERE ({room_filter})
          AND (BUILDING_CODE = ? OR ? IS NULL)
          AND (CALENDAR_DATE >= ? OR ? IS NULL)
          AND (CALENDAR_DATE <= ? OR ? IS NULL)
          AND SECTIONS.EVENT_STATUS = 'A'
          AND (
                (SECTIONS.COLLEGE = '{college_code}' OR '{college_code}' = '')
                OR EXISTS (
                    SELECT 1
                    FROM CALENDAR c2
                    INNER JOIN CALENDARDETAIL cd2 ON c2.EVENT_KEY = cd2.EVENT_KEY
                    INNER JOIN SECTIONS s2 ON cd2.ACADEMIC_YEAR = s2.ACADEMIC_YEAR AND 
                                            cd2.ACADEMIC_TERM = s2.ACADEMIC_TERM AND 
                                            cd2.EVENT_ID = s2.EVENT_ID AND 
                                            cd2.SECTION = s2.SECTION AND 
                                            cd2.EVENT_SUB_TYPE = s2.EVENT_SUB_TYPE
                    WHERE c2.ROOM_ID = CALENDAR.ROOM_ID
                      AND CAST(c2.CALENDAR_DATE as DATE) = CAST(CALENDAR.CALENDAR_DATE as DATE)
                      AND s2.EVENT_STATUS = 'A'
                      AND s2.COLLEGE = '{college_code}'
                      AND CALENDAR.START_TIME < c2.END_TIME
                      AND CALENDAR.END_TIME > c2.START_TIME
                )
          )
        GROUP BY SECTIONS.ACADEMIC_YEAR, 
                 SECTIONS.ACADEMIC_TERM, 
                 SECTIONS.ADDS, 
                 SECTIONS.EVENT_LONG_NAME, 
                 ROOM_ID, 
                 BUILDING_CODE, 
                 SECTIONS.ACADEMIC_SESSION, 
                 SECTIONS.EVENT_ID, 
                 SECTIONS.SECTION, 
                 CAST(CALENDAR_DATE as DATE), 
                 CAST(CALENDAR.START_TIME as time), 
                 CAST(CALENDAR.END_TIME as time), 
                 CALENDAR.DAY_OF_WEEK, 
                 CALENDAR.MEETING_TYPE, 
                 CALENDAR.CREATE_OPID, 
                 CALENDAR.REVISION_OPID,
                 SECTIONS.COLLEGE
    """

    # Facility database query
    facility_query = f"""
        SELECT 
            id, 
            room_id as Room, 
            building_code as Branch, 
            start_datetime as StartTime, 
            end_datetime as FinishTime, 
            title as Course, 
            instructor as Instructor
        FROM reservations
        WHERE 
            ({room_filter})
            AND (building_code = ? OR ? IS NULL)
            AND (CAST(start_datetime AS DATE) >= ? OR ? IS NULL)
            AND (CAST(end_datetime AS DATE) <= ? OR ? IS NULL)
            AND (isdeleted IS NULL OR isdeleted <> 1)
    """

    try:
        # Fetch events from primary database
        conn_primary = get_db_connection()
        cursor_primary = conn_primary.cursor()
        cursor_primary.execute(primary_query, params)
        primary_events = cursor_primary.fetchall()
        conn_primary.close()

        # Fetch events from facility database
        conn_facility = get_facility_db_connection()
        cursor_facility = conn_facility.cursor()
        cursor_facility.execute(facility_query, params)
        facility_events = cursor_facility.fetchall()
        conn_facility.close()

        # Format and combine events
        formatted_events = []

        # Process primary events
        for event in primary_events:
            start = f"{event.Date}T{event.Stime}"
            end = f"{event.Date}T{event.Etime}"

            # Detect clashes with other primary events
            clashes = [
                {
                    "room": e.Room,
                    "course": e.Course,
                    "instructor": e.Instructor,
                    "start": f"{e.Date}T{e.Stime}",
                    "end": f"{e.Date}T{e.Etime}"
                }
                for e in primary_events
                if e.Room == event.Room and
                   start < f"{e.Date}T{e.Etime}" and
                   end > f"{e.Date}T{e.Stime}" and
                   e != event
            ]
            
            # Set color based on meeting_type
            color = "pink" if event.MEETING_TYPE in ["FINAL", "MIDT"] else "red" if clashes else ""

            formatted_events.append({
                "title": event.Course,
                "room": event.Room,
                "start": start,
                "end": end,
                "instructor": event.Instructor,
                "branch": event.Branch,
                "term": event.Term,
                "session": event.Session,
                "meeting_type": event.MEETING_TYPE,
                "create_opid": event.CREATE_OPID,
                "revision_opid": event.REVISION_OPID,
                "color": color,
                "clashes": clashes,
                "adds": event.Adds,
                "isFromFacility": False,
                "college_code": event.college
            })
            

        # Process facility events
        for event in facility_events:
            start = event.StartTime.strftime("%Y-%m-%dT%H:%M:%S")
            end = event.FinishTime.strftime("%Y-%m-%dT%H:%M:%S")

            # Detect clashes with events from both sources
            clashes = [
                {
                    "room": e.Room,
                    "course": e.Course,
                    "instructor": e.Instructor,
                    "start": f"{e.Date}T{e.Stime}",
                    "end": f"{e.Date}T{e.Etime}"
                }
                for e in primary_events
                if e.Room == event.Room and
                   start < f"{e.Date}T{e.Etime}" and
                   end > f"{e.Date}T{e.Stime}"
            ] + [
                {
                    "room": e.Room,
                    "course": e.Course,
                    "instructor": e.Instructor,
                    "start": e.StartTime.strftime("%Y-%m-%dT%H:%M:%S"),
                    "end": e.FinishTime.strftime("%Y-%m-%dT%H:%M:%S")
                }
                for e in facility_events
                if e.Room == event.Room and
                   start < e.FinishTime.strftime("%Y-%m-%dT%H:%M:%S") and
                   end > e.StartTime.strftime("%Y-%m-%dT%H:%M:%S") and
                   e != event
            ]

            # Add facilityeventid for events from facility database
            formatted_events.append({
                "title": event.Course,
                "room": event.Room,
                "start": start,
                "end": end,
                "instructor": event.Instructor,
                "branch": event.Branch,
                "term": "",
                "session": "",
                "meeting_type": "",
                "create_opid": "",
                "revision_opid": "",
                "color": "green" if not clashes else "red",
                "clashes": clashes,
                "adds": "",
                "isFromFacility": True,
                "facilityeventid": event.id
            })
            

        return jsonify(formatted_events)

    except Exception as e:
        return jsonify({"error": f"Error fetching events: {str(e)}"}), 500

@events_bp.route('/free-rooms', methods=['POST'])
def get_free_rooms():
    filters = request.json
    building_code = filters.get("building_code")
    start_date = filters.get("start_date")
    end_date = filters.get("end_date")
    
    # Define time slots (1.5 hour intervals from 9 AM to 10 PM)
    time_slots = [
        ("09:00:00", "10:30:00"),
        ("10:30:00", "12:00:00"),
        ("12:00:00", "13:30:00"),
        ("13:30:00", "15:00:00"),
        ("15:00:00", "16:30:00"),
        ("16:30:00", "18:00:00"),
        ("18:00:00", "19:30:00"),
        ("19:30:00", "21:00:00"),
        ("21:00:00", "22:00:00")
    ]

    try:
        conn_primary = get_db_connection()
        cursor_primary = conn_primary.cursor()
        
        # Get all rooms with their capacities
        all_rooms_query = """
            SELECT DISTINCT c.ROOM_ID, r.MAX_OCCUPANCY as CAPACITY 
            FROM CALENDAR c
            LEFT JOIN ROOM r ON c.ROOM_ID = r.ROOM_ID 
            WHERE c.BUILDING_CODE = ?
            AND c.ROOM_ID IS NOT NULL
            AND c.ROOM_ID != ''
            GROUP BY c.ROOM_ID, r.MAX_OCCUPANCY
        """
        cursor_primary.execute(all_rooms_query, [building_code])
        rooms_data = {row.ROOM_ID: row.CAPACITY for row in cursor_primary.fetchall() if row.ROOM_ID}
        all_rooms = set(rooms_data.keys())

        # Generate list of dates between start and end date
        from datetime import datetime, timedelta
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')
        date_list = [(start + timedelta(days=x)).strftime('%Y-%m-%d') 
                    for x in range((end - start).days + 1)]

        # Initialize results dictionary with dates
        dates_results = {}

        # Process each date
        for current_date in date_list:
            time_slot_results = {}

            # Check availability for each time slot
            for start_time, end_time in time_slots:
                # Primary database query
                primary_query = """
                    SELECT DISTINCT ROOM_ID
                    FROM CALENDAR 
                    WHERE BUILDING_CODE = ?
                      AND CALENDAR_DATE = ?
                      AND (
                          (CAST(START_TIME as time) < ? AND CAST(END_TIME as time) > ?)
                          OR
                          (CAST(START_TIME as time) >= ? AND CAST(START_TIME as time) < ?)
                      )
                """
                
                params = [
                    building_code, current_date,
                    end_time, start_time,
                    start_time, end_time
                ]

                # Get booked rooms from primary database
                cursor_primary.execute(primary_query, params)
                primary_booked = set(row.ROOM_ID for row in cursor_primary.fetchall())
                
                # Get booked rooms from facility database
                conn_facility = get_facility_db_connection()
                cursor_facility = conn_facility.cursor()
                facility_query = """
                    SELECT DISTINCT room_id
                    FROM reservations
                    WHERE building_code = ?
                      AND CAST(start_datetime AS DATE) = ?
                      AND (isdeleted IS NULL OR isdeleted <> 1)
                      AND (
                          (CAST(start_datetime AS time) < ? AND CAST(end_datetime AS time) > ?)
                          OR
                          (CAST(start_datetime AS time) >= ? AND CAST(start_datetime AS time) < ?)
                      )
                """
                
                cursor_facility.execute(facility_query, params)
                facility_booked = set(row.room_id for row in cursor_facility.fetchall())
                
                # Calculate free rooms for this time slot
                booked_rooms = primary_booked.union(facility_booked)
                free_rooms = list(all_rooms - booked_rooms)
                free_rooms.sort()

                # Store results for this time slot with capacity info
                time_slot_results[f"{start_time}-{end_time}"] = {
                    "free_rooms": [{
                        "id": room,
                        "capacity": rooms_data.get(room, "N/A")
                    } for room in free_rooms],
                    "total_free": len(free_rooms)
                }

                conn_facility.close()

            # Store results for this date
            dates_results[current_date] = {
                "time_slots": time_slot_results
            }

        conn_primary.close()

        return jsonify({
            "dates": dates_results,
            "building_code": building_code
        })

    except Exception as e:
        print(f"Error in get_free_rooms: {str(e)}")  # Debug print
        return jsonify({"error": f"Error finding free rooms: {str(e)}"}), 500

@events_bp.route('/colleges', methods=['GET'])
def get_colleges():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Query to get unique colleges from SECTIONS table
        query = """
            SELECT DISTINCT COLLEGE 
            FROM SECTIONS 
            WHERE COLLEGE IS NOT NULL 
            ORDER BY COLLEGE
        """
        
        cursor.execute(query)
        colleges = [row.COLLEGE for row in cursor.fetchall()]
        conn.close()
        
        return jsonify(colleges)
    except Exception as e:
        return jsonify({"error": str(e)}), 500