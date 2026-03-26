# ESP32 Marauder Serial Web Panel

This project is a small Flask + Socket.IO web UI that connects to an ESP32 Marauder over a serial port.  
It reads the ESP32 serial output, extracts discovered Wi-Fi access points (SSID / MAC / cipher), and updates a live table in the browser.

## Features

- Live serial log in the browser (`log` panel)
- Processes discovered APs in the backend and emits a processed dataset over Socket.IO
- Groups results by **SSID**
- Shows:
  - SSID
  - MAC addresses (BSSID)
  - Cipher (derived from Marauder firmware output)
- Buttons to control the scan:
  - `Scan AP`
  - `Stop`
  - `Clear`

## Project Layout

- `marauder-serial.py` - Flask + Socket.IO backend
- `templates/index.html` - Frontend (Tailwind UI + Socket.IO client)

## Requirements

### Hardware

- ESP32 Marauder connected via serial (e.g. `/dev/ttyUSB0`)

### Python packages

- `pyserial`
- `flask`
- `flask_socketio`

## Setup
1. Create and activate a Python virtual environment (venv):

```bash
python3 -m venv venv
source venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Connect the ESP32 Marauder to your machine.
4. Edit the serial device path in `marauder-serial.py` if needed:

```python
ser = serial.Serial("/dev/ttyUSB0", 115200, timeout=0.5)
```

### Serial device permissions (`/dev/ttyUSB0`)

To access `/dev/ttyUSB0`, your user must have permission to read/write the serial device.
Most systems configure this via the `dialout` group (or a similar serial-access group).

Check your permissions (example):

```bash
ls -l /dev/ttyUSB0
```

If the device is owned by `root:dialout` (common case), add your user to the `dialout` group:

```bash
sudo usermod -aG dialout $USER
```

Then log out and back in (or reboot) so the new group membership takes effect.

If you cannot change group permissions, you can run the program with elevated privileges (not recommended):

```bash
sudo python marauder-serial.py
```

## Run

```bash
python marauder-serial.py
```

Then open in your browser:

- `http://<host>:5000/`

## Notes / Debugging

- The backend parses lines looking for `SSID:` or `ESSID:` and a MAC address pattern `XX:XX:XX:XX:XX:XX`.
- Cipher decoding uses `cypher_map` and expects the Marauder firmware to output a cipher code in the same token list as the SSID line.
- If the displayed SSID/cipher looks incorrect, check the raw serial output in the browser panel to adjust parsing rules.

## License

Add your preferred license here.

