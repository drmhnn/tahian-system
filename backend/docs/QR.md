# Job-slip QR code

## What it does
Every job slip has a QR code. A tailor scans the printed slip with the phone's normal camera, the phone opens TahiAN on that order, and the tailor
presses **Mark Ready for Pickup**. That button is the same one on the My Work page: it uses `change_stage()` and the Phase 4 pickup SMS, so the same rules apply
(one step only, no repeat, one text per order, a failed text never blocks the move).

**The QR code contains one web address and nothing else**: `APP_BASE_URL` + `/o/<order number>`, for example `https://tahian.example.com/o/1042`.
No measurements, phone numbers, prices, names or passwords. The picture is made by the `segno` package (`helpers.qr_svg()`), not by our own code.

## What happens when a code is scanned
1. Not signed in → the sign-in page (the app remembers only a local path such as `/o/1042`, never another website) → back to the order after signing in.
2. `/o/<id>` sends a **Tailor** to `/my-work/<id>` and **Owner/Staff** to Order Details. Opening the page **never changes the order**.
3. A Tailor sees the order only if it is **currently assigned to them** and not Claimed. Otherwise the answer is 403. (If the Owner reassigns the order, the old tailor's printed slip stops working for them.)
4. The tailor reads the measurements and presses **Mark Ready for Pickup**: a normal POST with the CSRF token. An order already Ready or Claimed cannot be completed again.

## APP_BASE_URL (in `.env`)
| Situation | Value |
|---|---|
| Only on the computer that runs the app (a phone cannot use it) | `APP_BASE_URL=http://127.0.0.1:5000` (default) |
| Testing with a phone on the same trusted Wi-Fi | `APP_BASE_URL=http://<PC address>:5000` |
| Real use, deployed with HTTPS | `APP_BASE_URL=https://your-shop-domain.example` (also set `SESSION_COOKIE_SECURE=true`) |

The value is read from `.env`, never from the browser's Host header, so nobody can make the app print a QR code that points somewhere else.
It must start with `http://` or `https://`. The slip page on screen warns (it is hidden when printing) if the address is still a local one that a phone cannot reach.
Restart the app after changing it. Slips printed before the change keep the old address.

## Testing with a smartphone on your own Wi-Fi (trusted network only)
1. Find the PC address: PowerShell → `ipconfig` → "IPv4 Address" of the Wi-Fi adapter (for example `192.168.1.20`).
2. In `.env` set `APP_BASE_URL=http://192.168.1.20:5000`.
3. Start the app so other devices can reach it, **without debug mode**:
   `flask --app app run --host 0.0.0.0`
   **Never** use `--debug` (or `python app.py`, which turns debug on) together with `--host 0.0.0.0`: the debugger lets anyone who can reach the page run code on your PC.
4. Windows Firewall: the first time, Windows asks to allow Python; allow it for **Private** networks only. Or add the rule yourself (PowerShell as administrator):
   `New-NetFirewallRule -DisplayName "TahiAN test" -Direction Inbound -Protocol TCP -LocalPort 5000 -Profile Private -Action Allow`
   and remove it afterwards: `Remove-NetFirewallRule -DisplayName "TahiAN test"`.
5. Phone on the same Wi-Fi: open `http://192.168.1.20:5000/login` once to check it loads, then print or show a slip and scan it with the camera.
6. When finished, stop the app (Ctrl+C) and remove the firewall rule.

Do not use a public tunnel or forward a router port to the demonstration app: it has demo accounts and fictional data. For real use deploy it behind HTTPS (hosting is not part of this project yet).
Plain `http://` on a phone browser works for testing, but passwords then travel unencrypted; use only a network you trust.

## What was and was not tested
Automated tests (`tests/test_qr.py`) check the address inside the code, the redirect and sign-in return, assignment and role rules, that scanning changes nothing,
and that the button reuses the Phase 4 workflow with no duplicate move or text. A headless desktop browser (phone-sized window) followed the scan path.
**Not tested by the build: a real smartphone camera scanning a real printed slip.** Please do this on your own devices (`docs/MANUAL-CHECKLIST.md`).
