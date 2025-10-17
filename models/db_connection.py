import pyodbc
from config import Config

def get_db_connection():
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={Config.DB_CONFIG['server']};"
        f"DATABASE={Config.DB_CONFIG['database']};"
        f"UID={Config.DB_CONFIG['username']};"
        f"PWD={Config.DB_CONFIG['password']}"
    )
    return pyodbc.connect(conn_str)

def get_facility_db_connection():
    conn_str = (
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={Config.FACILITY_DB_CONFIG['server']};"
        f"DATABASE={Config.FACILITY_DB_CONFIG['database']};"
        f"UID={Config.FACILITY_DB_CONFIG['username']};"
        f"PWD={Config.FACILITY_DB_CONFIG['password']}"
    )
    return pyodbc.connect(conn_str)