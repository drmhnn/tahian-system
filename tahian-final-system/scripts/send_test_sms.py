"""Send ONE real test text to a number you control, to check your Semaphore setup (see docs/USER-GUIDE.md, "Testing live mode once").
Does not touch the database or any customer. Uses one SMS credit.
    python scripts/send_test_sms.py 09XXXXXXXXX
Needs SMS_MODE=live and SEMAPHORE_API_KEY in .env. If SMS_ALLOWED_RECIPIENTS is set, the number must be in it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sms
from app import create_app


def main():
    if len(sys.argv) != 2 or sms.normalize_mobile(sys.argv[1]) is None:
        sys.exit("Usage: python scripts/send_test_sms.py 09XXXXXXXXX   (your own mobile number)")
    number = sms.normalize_mobile(sys.argv[1])
    app = create_app()
    if app.config["SMS_MODE"] != "live":
        sys.exit("SMS_MODE is not 'live', so nothing was sent. Set SMS_MODE=live and SEMAPHORE_API_KEY in .env first.")
    if input("Send one real text to %s now? Type yes: " % number).strip().lower() != "yes":
        sys.exit("Cancelled. Nothing was sent.")
    with app.app_context():
        result = sms.deliver(number, "%s: this is a TahiAN SMS setup check. No action needed." % app.config["SMS_SHOP_NAME"])
    print("Result:", result)   # status 'accepted' means the provider took it; check your phone to confirm it arrived


if __name__ == "__main__":
    main()
