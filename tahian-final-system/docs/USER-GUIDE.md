# User guide

## Roles and permissions

| Area | Owner | Staff | Tailor |
|---|---|---|---|
| Dashboard, Orders, Customers, Production Kanban, Inventory | yes | yes | no |
| Create orders, record payments | yes | yes | no |
| Assign or reassign a tailor (orders that are not Claimed) | yes | yes | no |
| Move orders between stages | any single step | any single step except undoing a claim | own assigned orders, In Progress to Ready only |
| Mark or unmark Rush after creation, undo a claim | yes | no | no |
| Reports and CSV export, Manage Tailors | yes | no | no |
| My Work (own assigned orders) | no | no | yes |

Permissions are checked on the server for every request; hiding a link is only cosmetic. Production has exactly three stages:
In Progress, Ready for Pickup, Claimed. Claiming an order with an unpaid balance asks for confirmation and never marks it as paid. The Orders table shows any outstanding balance as "Unpaid ₱X remaining"; it has no separate "Partial" label, and Order Details lists each payment.

## Everyday workflow

1. Register the customer (Customers or Add Customer) and save their measurements. A change creates a new measurement version; older orders keep the exact numbers they used.
2. Create the order (garment, quantity, deadline, Rush, optional tailor, price and optional down payment). Print the job slip from Order Details.
3. The tailor sees the order under My Work and presses Mark Ready for Pickup. The pickup SMS is created at that moment.
4. Record further payments on Order Details. When the customer collects the order, mark it Claimed.
5. Owner: Reports show cash and GCash received by payment date and claimed orders by claim date.

Search: the header box finds customers, orders and materials (tailors only find their own orders). In the Orders search, part of the number shown on screen is enough: `104`, `ord 104` or `ORD-104` all find ORD 1041 (spaces and hyphens are ignored); a customer's name also works. Ctrl+K (Windows) or Cmd+K (Mac) jumps to it.
The search boxes on Orders, Customers and Inventory update the list as you type; Enter also works. Orders can be sorted by newest, most urgent (earliest due date first; for the same date Rush first) or latest due date, and filtered to Rush orders. The Production Kanban supports instant search and drag-and-drop and shows the earliest due dates first.
A blue "New" badge appears beside an order number for 24 hours after the order is created (not after it is edited or paid) and disappears when the order is Claimed.
Pop-ups for typing data (customer, payment, material, tailor, measurements) do not close when you click outside them; if you press Escape or Cancel after typing, you are asked before the text is thrown away.

## Accounts

There is no public registration and no account screen in the application. Accounts are created on the server, from the project folder with the virtual environment active:

```
python scripts/create_user.py       # new Owner, Staff or Tailor account (password typed hidden, at least 10 characters)
python scripts/reset_password.py    # new password for an existing account
python scripts/check_setup.py       # read-only check of the database, record counts and tailor links
```

Each script prints which database it is about to change, so check that line first. A Tailor needs a login **and** a tailor record linked to it: `create_user.py` offers to create both together,
or use Owner, Manage Tailors, Add or Edit tailor, "Login account". A Tailor without a linked login cannot sign in, and a tailor login without a record sees nothing (`check_setup.py` warns about this).

Demonstration accounts (`demo_owner`, `demo_staff1`, `demo_staff2`, `demo_tailor1` to `demo_tailor5`) exist only in `tahian_demo_db`. Their generated passwords are in `demo-accounts.private.txt` (private, never uploaded). See `docs/DATABASE-SETUP.md`.
The development database `tahian_db` keeps the older practice accounts (`demo_owner`, `demo_staff`, `demo_tailor`, `demo_tailor2`; password in `seed.sql`).

## Pickup SMS

One text is sent when an order first becomes Ready for Pickup, from any screen. The message contains the shop name, the customer's name, the order number and the balance.
It is never sent when pages are viewed, payments are recorded, tailors are reassigned or the order is claimed, and orders that were already Ready before the feature existed get nothing.

Settings in `.env`:

| Setting | Meaning |
|---|---|
| `SMS_MODE=simulation` (default) | The message is built and recorded as "simulated". Nothing is sent and no provider is contacted. |
| `SMS_MODE=live` | Sends through Semaphore (https://semaphore.co). Requires `SEMAPHORE_API_KEY`. Never use it with the demonstration data: in live mode a number that starts with `0900` (all fictional demonstration numbers) is refused and nothing is sent. |
| `SEMAPHORE_API_KEY`, `SEMAPHORE_SENDER_NAME` | From your Semaphore account. Never commit the key. The sender name is optional. |
| `SMS_ALLOWED_RECIPIENTS` | Optional list of numbers (09XXXXXXXXX, comma-separated). When set, live mode texts only these numbers. Keep it set while any demonstration data exists. |
| `SMS_SHOP_NAME`, `SMS_TIMEOUT_SECONDS` | Start of the text (default Morsons HOME Industries); seconds to wait for the provider (default 10). |

Each attempt is a row in `notification_logs`; nothing is overwritten. Statuses shown in the Pickup Notice Preview on Order Details (Owner and Staff only). An order still In Progress shows the text that will be sent, marked "Preview · not sent":

| Status | Meaning | Retry |
|---|---|---|
| pending | Saved, not sent yet. After 5 minutes it is shown as unknown. | no |
| simulated | Shown as "SMS simulated": the message was recorded and no text was sent. | no |
| accepted | The provider took the message. This is not proof that the phone received it; delivery is never claimed. | no |
| failed | Rejected or never reached the provider. | Retry button; automatic only if marked retryable |
| unknown | Timeout or unreadable answer; the text may or may not have been sent. | Retry button only (it may send a second text); never automatic |

**For the recorded demonstration:** keep `SMS_MODE=simulation` (the default, and what `.env.demo.example` sets). Marking an order Ready then records the exact message in the Pickup Notice Preview with the status "SMS simulated".
No account, subscription, credit or internet connection is needed, and no phone receives anything. Do not say in the video that a text was delivered.

**Simulated, accepted and delivered are different things.** Simulated: TahiAN wrote the message and recorded it; no provider was contacted. Accepted: Semaphore took the message for sending; it does not prove the phone received it.
Delivered: the handset received it. TahiAN records the first two and never claims the third, because the provider gives no delivery confirmation to the application.

**For real use:** create a Semaphore account, buy credits, register a sender name if wanted, put the key in `SEMAPHORE_API_KEY`, keep `SMS_ALLOWED_RECIPIENTS` to your own number for the first test, run `send_test_sms.py` (below), and only then set live mode.
Customers' numbers must be real, correctly typed (09XXXXXXXXX) and the customers should know they will be texted. The project group has not tested live delivery.

An order is texted automatically at most once. Moving it back to In Progress and to Ready again does not send another; use Retry SMS on Order Details if a second text is wanted.
A customer without a valid mobile number is recorded as failed and the order still moves.

Automatic retry of failures that are safe to repeat (connection refused, HTTP 429), at most three attempts per order:

```
python scripts/retry_sms.py
```

Run it by hand or every 10 minutes with Windows Task Scheduler. It is only needed in live mode and sends nothing in simulation mode.

Testing live mode once, with your own phone: set `SMS_MODE=live`, your key and `SMS_ALLOWED_RECIPIENTS=09XXXXXXXXX` (your own number), run
`python scripts/send_test_sms.py 09XXXXXXXXX` and answer `yes`. It uses one credit and shows the provider's answer. Then return to `SMS_MODE=simulation`.
Real delivery through Semaphore has not been tested by the project group; the number format and error behaviour should be confirmed in that test.

## Job slip QR codes

The QR code on the job slip contains only a web address: `APP_BASE_URL` plus `/o/<order number>`. It holds no measurements, contact details, prices or passwords.

When a tailor scans it with the phone camera: the phone opens that address, asks for sign-in if needed (and returns to the order), and shows the order if it is
currently assigned to that tailor and not Claimed (otherwise access is refused). Opening the page changes nothing. The order moves to Ready for Pickup only when the tailor
presses Mark Ready for Pickup, which uses the same stage-change rules and SMS as every other screen. Owner and Staff who scan a code land on Order Details.
If the Owner reassigns an order, the old tailor can no longer open it with the printed slip and the new tailor can.

`APP_BASE_URL` in `.env` (restart the app after changing it; slips printed earlier keep the old address):

| Situation | Value |
|---|---|
| Same computer only (phones cannot use it) | `http://127.0.0.1:5000` (default) |
| Testing with a phone on a trusted Wi-Fi network | `http://<PC address>:5000` |
| Deployed with HTTPS | `https://your-domain` and `SESSION_COOKIE_SECURE=true` |

The address is read from the settings and never from the browser's Host header. While it is still the local address, the slip page shows a warning on screen (not on paper) that phones cannot open the code.

### Opening a job slip from a smartphone (Windows, trusted Wi-Fi, for testing)

Needed: the computer and the phone on the **same Wi-Fi network** (not guest Wi-Fi that isolates devices, and not mobile data).

1. Find the computer's address: `ipconfig`, then the "IPv4 Address" of the Wi-Fi adapter, for example `192.168.1.20`.
2. In the settings file you use (`.env` or `.env.demo`) set `APP_BASE_URL=http://192.168.1.20:5000`. Do not leave `127.0.0.1` or `localhost`: the phone would read that as itself and the QR code would open nothing.
3. Allow the port on **Private** networks only (PowerShell as administrator), and remove the rule afterwards:
   ```
   New-NetFirewallRule -DisplayName "TahiAN test" -Direction Inbound -Protocol TCP -LocalPort 5000 -Profile Private -Action Allow
   Remove-NetFirewallRule -DisplayName "TahiAN test"
   ```
4. Start the application for the network (for the demonstration database: `$env:TAHIAN_ENV_FILE = ".env.demo"` first):
   ```
   python scripts/run_lan.py
   ```
   It starts Flask with the debugger **off** (never combine `--host 0.0.0.0` with debug mode or `python app.py`: the debugger would let anyone on the network run code on your computer),
   prints the address and warns if `APP_BASE_URL` is wrong for a phone. Stop it with Ctrl+C when finished.
5. On the phone open `http://192.168.1.20:5000/login` first. If the page loads, the network path works.
6. On the computer sign in as Owner or Staff, open an order, **make a new slip** (a slip printed earlier keeps the address it had), and scan the QR code with the phone camera.
7. The phone asks for the tailor's sign-in. Sign in as the tailor the order is assigned to (an order assigned to someone else is refused). The order opens; opening it changes nothing.
8. Press Mark Ready for Pickup, then on the computer open Order Details and confirm that the stage is Ready for Pickup, the history shows the tailor's name and the time, and a pickup message was recorded.

Authentication, role checks and CSRF protection apply to the QR address exactly as to every other page. Do not use a public tunnel or router port forwarding for the demonstration system.
Plain `http://` sends passwords unencrypted; use it only on a network you trust. Real use needs a production web server with HTTPS (see "Preparing for real use").
**Not yet tested:** scanning with a physical phone. The server side (route, sign-in, authorization, no debugger on the network) was tested on a computer; the phone steps above still have to be tried locally.

## Offline behaviour (Tailor)

On My Work, Mark Ready for Pickup is sent to the server immediately. If the phone is offline, the tap is kept in that browser and the card says
"Waiting to sync. Not saved yet." The browser stores only the order number, a request id and the expected stage (no names, numbers or measurements), separately for each login.

What happens next (checked in a browser with the connection switched off and on):

| Situation | Result |
|---|---|
| Tap while offline | Queued; nothing changes on the server. Tapping twice queues it once. |
| Connection returns (or Try now) | Sent automatically; the order becomes Ready, one history row and one pickup message are recorded, the queue empties. |
| The same request is sent again | The server answers "already saved"; no second history row and no second message. |
| The tailor was signed out (expired or cleared) | The tap stays queued with "Please sign in again"; it is sent after signing in again and opening My Work. |
| Someone else already moved the order | Refused with a message; nothing is overwritten and the queue entry is removed. |
| The order was reassigned to another tailor | Refused (403 equivalent); the queue entry is removed. |

The server repeats every normal check (role, assignment, stage, request id), so a late tap can never do more than a live one.

Limits: the page must already be open when the signal drops (no offline page loading), only this one action is queued, nothing is sent while the browser is closed,
and clearing browser data removes unsent taps. A refused tap shows a message that tells the tailor to reload. Real behaviour on a phone with a weak mobile signal was not tested.
This is a partial implementation of the offline requirement (see `docs/PROJECT-GUIDE.md`).

## Demonstration date

The small practice database `tahian_db` (and the test database) was built around 28 October 2026. With `DEMO_DATE=2026-10-28` in `.env`, the application treats that day as "today"
(due today, overdue, report periods, new payment and order dates) and shows a small "Demo data · October 28, 2026" label in the header.
With `DEMO_DATE=` empty, the real Asia/Manila date is used and no label appears. Stored dates are never changed by this setting.

`tahian_demo_db` does not use a fixed date: its dates are relative to the day it was seeded, so keep `DEMO_DATE=` empty (as `.env.demo.example` does) and seed again on the recording day (`docs/DATABASE-SETUP.md`).
The New badge compares with the database clock, so it shows for 24 hours after an order is created whatever `DEMO_DATE` says.

## Preparing for real use

1. Use the separate, empty `tahian_production_db` and create the first Owner and the employee accounts as described in `docs/DATABASE-SETUP.md`
   ("Clean production database"). If the demonstration database is ever used with real people, disable the demonstration accounts in pgAdmin:
   `UPDATE users SET is_active = false WHERE username LIKE 'demo\_%';`
2. Leave `DEMO_DATE=` empty in `.env`.
3. Keep `SMS_MODE=simulation` until the Semaphore test above has succeeded and customers have agreed to receive texts. Set `SMS_ALLOWED_RECIPIENTS` while any fictional customers exist.
4. Serve the site over HTTPS, set `SESSION_COOKIE_SECURE=true` and set `APP_BASE_URL` to the public address. Do not run with `python app.py` (debug mode) on a server.
5. Use a long random `SECRET_KEY` and the limited database login `tahian_app` (`docs/DATABASE-SETUP.md`).
