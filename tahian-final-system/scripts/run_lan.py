"""Start TahiAN so a phone on the same trusted Wi-Fi can open it (for the QR job-slip demonstration).

    python scripts/run_lan.py            (port 5000; another port: --port 5001)

Debug mode and the reloader are forced OFF here, whatever FLASK_DEBUG says: the Flask debugger would let anyone on the network run
code on this computer. This is the plain http:// development server for a network you trust. It is NOT for the internet:
real use needs a production server and HTTPS (docs/USER-GUIDE.md)."""
import argparse
import socket
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app


def lan_address():
    """This computer's address on the local network (what the phone must use), or None. Nothing is sent: a UDP 'connect' only picks the route."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("10.255.255.255", 1))
        return probe.getsockname()[0]
    except OSError:
        return None
    finally:
        probe.close()


def advice(base_url, address, port, secure_cookie):
    """Lines that explain what is wrong with the current settings (an empty list means they look right for a phone)."""
    notes = []
    if urlparse(base_url).hostname in ("127.0.0.1", "localhost"):
        notes.append("APP_BASE_URL is %s. A phone reads that as ITSELF, so scanning a QR code will fail." % base_url)
        if address:
            notes.append("Set  APP_BASE_URL=http://%s:%d  in your settings file, restart this script, then print the job slip again." % (address, port))
    elif address and address not in base_url:
        notes.append("APP_BASE_URL (%s) does not contain this computer's current address (%s). Check it if the phone cannot connect." % (base_url, address))
    if secure_cookie:
        notes.append("SESSION_COOKIE_SECURE is true, but this is plain http: the phone will not stay signed in. Set it to false for this test.")
    return notes


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    app = create_app()
    address = lan_address()
    print("TahiAN for a phone on the same Wi-Fi. Debugger: OFF. Reloader: OFF. Stop with Ctrl+C.")
    print("This computer's address on the network: %s" % (address or "not found (are you connected to Wi-Fi?)"))
    if address:
        print("Test on the phone first:  http://%s:%d/login" % (address, args.port))
    print("QR codes will point to:   %s/o/<order number>" % app.config["APP_BASE_URL"])
    for note in advice(app.config["APP_BASE_URL"], address, args.port, app.config["SESSION_COOKIE_SECURE"]):
        print("WARNING: " + note)
    app.run(host="0.0.0.0", port=args.port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
