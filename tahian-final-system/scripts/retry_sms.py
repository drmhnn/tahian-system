"""Try again the pickup SMS that failed in a way that is safe to repeat (see docs/USER-GUIDE.md, "Pickup SMS").
Run it from the project folder with the virtual environment active:
    python scripts/retry_sms.py
Run it by hand, or every 10 minutes with Windows Task Scheduler / cron. It never repeats uncertain ("unknown") or permanent failures,
and never makes more than 3 attempts for one order. In simulation mode it sends nothing."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sms
from app import create_app


def main():
    app = create_app()
    with app.app_context():
        retried = sms.retry_safe_failures()
    print("Mode: %s. Retried %d pickup SMS." % (app.config["SMS_MODE"], retried))


if __name__ == "__main__":
    main()
