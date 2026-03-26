import re
import serial
import threading
import time
from flask import Flask, render_template
from flask_socketio import SocketIO

# -----------------------------------------------------------------------------
# Hardware configuration (ESP32) and Flask-SocketIO server
# -----------------------------------------------------------------------------

try:
    # Open the serial port where the ESP32 Marauder is connected
    ser = serial.Serial("/dev/ttyUSB0", 115200, timeout=0.5)
    time.sleep(3)
    ser.reset_input_buffer()
    ser.reset_output_buffer()
except Exception as e:
    print(e)
    print("Error connecting to the ESP32")
    exit(1)

app = Flask(__name__)
socketio = SocketIO(app)

# -----------------------------------------------------------------------------
# Backend state and logic to process Marauder output
# -----------------------------------------------------------------------------

# In-memory structure with the discovered APs:
# {
#   "MiWifi": {
#       "macs": {"AA:BB:CC:DD:EE:FF", "11:22:33:44:55:66"},
#       "cyphers": {"WPA2", "WPA3"}
#   },
#   ...
# }
ssid_map = {}

# Regular expressions to extract SSID/ESSID and MAC from each text line
SSID_RE = re.compile(r"SSID:\s*([^,]+)", re.IGNORECASE)
ESSID_RE = re.compile(r"ESSID:\s*([^,]+)", re.IGNORECASE)
MAC_RE = re.compile(r"([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){5})")

# Cipher code mapping (as provided by the Marauder firmware) to human-readable names.
cypher_map = {
    "01": "Open",
    "02": "WEP",
    "11": "WPA",
    "21": "WPA2",
    "31": "WPA2/WPA3",
}


def process_serial_line(line: str) -> None:
    """
    Process a line received from the ESP32 serial output.

    - Extract SSID / ESSID and the MAC (BSSID).
    - Update the in-memory ssid_map structure.
    - When new data is discovered (new SSID or new MAC/cipher for an SSID),
      emit the fully processed map to the frontend via Socket.IO.
    """
    line = line.strip()
    if not line:
        return

    # Try to extract the SSID from either "SSID:" or "ESSID:"
    m = SSID_RE.search(line) or ESSID_RE.search(line)
    if not m:
        return

    # The Marauder typically sends something like:
    # "MiWifi 21 06"  -> SSID, cipher code, channel
    #
    # To avoid breaking if the format shifts slightly, we parse defensively.
    parts = m.group(1).split()
    if len(parts) >= 3:
        # Treat everything except the last two fields as the SSID name
        ssid = " ".join(parts[:-2]).strip()
        cypher_code = parts[-2]
    else:
        # Fallback: take everything as the SSID and mark cipher as unknown
        ssid = m.group(1).strip()
        cypher_code = None

    if not ssid:
        return

    # Translate cipher code into a readable value (if known)
    if cypher_code:
        cypher = cypher_map.get(cypher_code, cypher_code)
    else:
        cypher = "Unknown"

    if not ssid:
        return

    # Find the first MAC with format XX:XX:XX:XX:XX:XX
    m_mac = MAC_RE.search(line)
    if not m_mac:
        return
    mac = m_mac.group(1).upper()

    # Update the in-memory entry for this SSID
    entry = ssid_map.setdefault(ssid, {"macs": set(), "cyphers": set()})

    new_mac = mac not in entry["macs"]
    new_cypher = cypher not in entry["cyphers"]

    if not (new_mac or new_cypher):
        # Nothing new to report
        return

    if new_mac:
        entry["macs"].add(mac)
    if new_cypher:
        entry["cyphers"].add(cypher)

    # Send the full processed map to the frontend
    payload = {
        "ssid_map": {
            name: {
                "macs": sorted(list(data["macs"])),
                "cyphers": sorted(list(data["cyphers"])),
            }
            for name, data in ssid_map.items()
        }
    }
    socketio.emit("aps", payload)


def read_serial():
    """
    Main serial reading loop.

    - Read raw data from the ESP32.
    - Forward raw text to the frontend over the "log" channel (for debugging).
    - Reconstruct complete lines and pass them to process_serial_line().
    """
    buffer = ""
    while True:
        try:
            # Read whatever is available in the port (or at least 1 byte)
            raw = ser.read(ser.in_waiting or 1).decode(errors="ignore")
            if not raw:
                continue

            # Emit raw serial output to the browser UI
            socketio.emit("log", raw)

            # Accumulate into a buffer until complete lines are available
            buffer += raw
            lines = buffer.split("\n")
            buffer = lines.pop()  # last chunk (possibly incomplete)

            for line in lines:
                process_serial_line(line)

        except Exception as e:
            print("Error reading from the serial port:", e)


# Background thread that keeps serial reading active
threading.Thread(target=read_serial, daemon=True).start()

# ----------- Web page -----------

@app.route("/")
def index():
    return render_template("index.html")

# ----------- HTTP commands (triggered by frontend buttons) -----------

@app.route("/scan")
def scan():
    ser.write(b"scanap\r\n")
    return "ok"

@app.route("/stop")
def stop():
    ser.write(b"stopscan\r\n")
    return "ok"

@app.route("/clear")
def clear():
    """
    Clear both the device-side scan state (ESP32) and the backend in-memory state.
    Also notifies the frontend so it can reset the table.
    """
    ssid_map.clear()
    # Notify the frontend that there are no networks registered
    socketio.emit("aps", {"ssid_map": {}})
    ser.write(b"clear\r\n")
    return "ok"

# ----------- SERVIDOR -----------

socketio.run(app, host="0.0.0.0", port=5000, allow_unsafe_werkzeug=True)
