import socket
import json

# The exact dummy payload from our API contract
payload = {
    "device_id": "test-123",
    "timestamp": "2026-03-31T15:00:00Z",
    "location": {"lat": 12.8688, "lon": 74.8430},
    "raw_text": "Need boat. Water is rising fast."
}

def send_test_alert():
    try:
        # Create a TCP/IP socket
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        
        # Connect to the base station
        print("Connecting to localhost:8888...")
        client.connect(('localhost', 8888))
        
        # Convert JSON to a string and encode it to bytes, then send
        data = json.dumps(payload).encode('utf-8')
        client.send(data)
        print("✅ Payload sent successfully!")
        
        client.close()
    except ConnectionRefusedError:
        print("❌ Connection refused. Make sure main.py is running in another terminal!")

if __name__ == "__main__":
    send_test_alert()