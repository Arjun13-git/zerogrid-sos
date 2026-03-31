import socket
import threading
import sqlite3
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Configuration
DB_FILE = "alerts.db"
SOCKET_HOST = "0.0.0.0" # Listen on all interfaces (crucial for Wi-Fi Direct)
SOCKET_PORT = 8888

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

# ==========================================
# 1. DATABASE SETUP
# ==========================================
def init_db():
    """Initializes the SQLite database and creates the alerts table."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            lat REAL,
            lon REAL,
            raw_text TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()
    logging.info("Database initialized successfully.")

def save_alert_to_db(alert_data):
    """Saves a parsed JSON payload to the database."""
    try:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        
        # Extract nested location safely
        lat = alert_data.get("location", {}).get("lat")
        lon = alert_data.get("location", {}).get("lon")
        
        cursor.execute('''
            INSERT INTO alerts (device_id, timestamp, lat, lon, raw_text)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            alert_data.get("device_id", "unknown"),
            alert_data.get("timestamp", "unknown"),
            lat,
            lon,
            alert_data.get("raw_text", "")
        ))
        conn.commit()
        conn.close()
        logging.info(f"Alert saved to DB from device: {alert_data.get('device_id')}")
    except Exception as e:
        logging.error(f"Failed to save to DB: {e}")

# ==========================================
# 2. BACKGROUND SOCKET SERVER
# ==========================================
def socket_server_loop():
    """Runs continuously in a background thread to listen for Android payloads."""
    server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    
    server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    
    try:
        server_socket.bind((SOCKET_HOST, SOCKET_PORT))
        server_socket.listen(5) # Allow queueing up to 5 connections
        logging.info(f"Socket server listening on {SOCKET_HOST}:{SOCKET_PORT}...")
        
        while True:
            client_socket, addr = server_socket.accept()
            logging.info(f"Connection established with edge node: {addr}")
            
            # Read data from the Android device
            data = client_socket.recv(4096).decode('utf-8')
            if data:
                try:
                    alert_json = json.loads(data)
                    logging.info(f"Received payload: {alert_json}")
                    save_alert_to_db(alert_json)
                except json.JSONDecodeError:
                    logging.error("Received malformed JSON payload.")
            
            client_socket.close()
    except Exception as e:
        logging.error(f"Socket server error: {e}")
    finally:
        server_socket.close()

# ==========================================
# 3. FASTAPI SETUP
# ==========================================
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize DB and start socket listener
    init_db()
    socket_thread = threading.Thread(target=socket_server_loop, daemon=True)
    socket_thread.start()
    yield
    # Shutdown logic (if any) goes here

app = FastAPI(title="zerogrid-sos Base Station", lifespan=lifespan)

# Allow React frontend to fetch data without CORS blocks
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], # In production restrict this, but for hackathons '*' is fine
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/alerts")
def get_alerts():
    """REST endpoint for the React frontend to poll stored alerts."""
    conn = sqlite3.connect(DB_FILE)
    # Return rows as dictionaries instead of tuples
    conn.row_factory = sqlite3.Row 
    cursor = conn.cursor()
    
    cursor.execute("SELECT * FROM alerts ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()
    
    # Convert SQLite rows to a list of dicts
    alerts = [dict(row) for row in rows]
    return {"status": "success", "count": len(alerts), "data": alerts}

# ==========================================
# EXECUTION
# ==========================================
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)