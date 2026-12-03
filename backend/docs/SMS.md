# Pickup SMS (Phase 4)

One text is sent to the customer when their order **first** becomes *Ready for Pickup* (SRS FR-16 / US-06).
The code is one small file, `sms.py`. The trigger is one call inside `production.change_stage()`.

## 1. Provider

**Semaphore** (https://semaphore.co), a Philippine SMS service. The SRS only says "one external third-party SMS gateway API" and never names a
provider, so this is a **group choice that your adviser or client should approve**; the module is small enough to swap.
Only what Semaphore's own documentation page (https://api.semaphore.co/docs, read on 3 Dec 2026) states is used:

| Item | What the code does | Documented? |
|---|---|---|
| Address | `POST https://api.semaphore.co/api/v4/messages` | Yes |
| Fields | `apikey`, `number`, `message`, optional `sendername` (form-encoded, as in the page's cURL example) | Yes |
| Answer | JSON with `message_id` and `status` (Queued / Pending / Sent / Failed / Refunded) | Yes (field list; the page shows no sample for this endpoint) |
| Number format | `09XXXXXXXXX` (the page's examples use both `09…` and `639…`) | Examples only; no rule is stated, **so check it in the one-real-message test** |
| Error codes and bodies | Not documented. Any HTTP 4xx = rejected (not retried), 429 = too many requests (retry), anything else = result unknown | **No** |
| Delivery to the handset | Not offered. "Sent" means handed to the network | Yes, so the app never says "delivered" |
| Messages starting with `TEST` | Silently ignored by Semaphore, so our text starts with the shop name | Yes |

Nothing here was run against Semaphore (no account, no credits). **No real SMS was sent in any test.**

## 2. When it is sent

Only when `change_stage()` commits a move **In Progress → Ready for Pickup**, from any screen (Tailor workspace, Kanban, Order Details).
Never from page views, refresh, payments, assignment, edits, Rush, claiming, or when Phase 4 is installed or the app starts.
Orders that are already Ready get nothing (the Order Details page says "Not sent (Ready before automatic SMS began)").

Sequence inside `change_stage()`: lock the order → move it → write the stage log → write one `pending` row in `notification_logs`
(same transaction) → **commit** → send → save the result. A rolled-back move leaves no SMS row. A problem while sending never undoes the move.

## 3. The message

`<shop name>: Hi <customer name>, your order ORD <number> is ready for pickup. Balance due: PHP 600.00.`
or `... It is fully paid.` The balance comes from the same `get_balance()` as everywhere else. No measurements, no address, no hours, no phone number.
"PHP" is used instead of ₱ because Semaphore does not document how it counts non-ASCII characters. The shop name is `SMS_SHOP_NAME` (default Morsons HOME Industries).

## 4. Modes and settings (`.env`)

| Setting | Meaning |
|---|---|
| `SMS_MODE=simulation` (default) | The message is built and recorded as **simulated**. Nothing is sent, no provider is contacted, no credits are used. |
| `SMS_MODE=live` | Really sends through Semaphore. Needs `SEMAPHORE_API_KEY`. **Do not use live mode with the demonstration data** (fake customers). |
| `SEMAPHORE_API_KEY` | From your Semaphore account. Never commit it. Empty in `.env.example`. |
| `SEMAPHORE_SENDER_NAME` | Optional; empty = your account's default sender name. |
| `SMS_ALLOWED_RECIPIENTS` | Optional safety list. When set, live mode texts **only** these numbers (others are recorded as failed). Use it while testing. |
| `SMS_SHOP_NAME`, `SMS_TIMEOUT_SECONDS` | Wording at the start of the text; seconds to wait for the provider (default 10). |

## 5. Statuses (table `notification_logs`; each attempt is its own row, nothing is overwritten)

| Status | Shown on Order Details as | Meaning | Retry? |
|---|---|---|---|
| `pending` | SMS pending | Saved, not sent yet. Older than 5 minutes it is shown as *unknown* (the app stopped before it saw the answer). | No |
| `simulated` | SMS simulated (nothing was sent) | Test mode. | No |
| `accepted` | SMS accepted by provider | Semaphore took it. **Not** proof that the phone received it. | No |
| `failed` | SMS failed (+ reason) | Rejected or never reached the provider. | Yes (button); automatic only if `retryable` |
| `unknown` | SMS result unknown | A timeout, HTTP 5xx or unreadable answer: the text may or may not have gone out. | Button only (the page warns it may send a second text); **never automatic** |
| `delivered` | (never set) | Reserved. Semaphore's documented API gives no handset delivery report, so the app does not claim it. | |

Also recorded: recipient, exact message text, provider message id, error text, attempt number, time.
A customer without a valid mobile number is recorded as `failed` ("no valid mobile number") and the order still moves.

## 6. Duplicates and retries

- **One automatic text per order.** If the order already has *any* notification row (even failed or simulated), moving it back to In Progress and to Ready
  again does **not** send again. (Rule chosen to avoid texting a customer twice after a correction. If staff really want another text, use Retry.)
- Double click, repeated request, refresh, two people at once: stopped by the existing `request_id` check, the stale-stage check and the order row lock; the SMS row is written once.
- We do **not** claim "exactly once". Semaphore documents no idempotency key, so a crash between "provider accepted" and "result saved" leaves `pending` → shown as unknown.
- **Automatic retry** (`python scripts/retry_sms.py`, run by hand or every 10 minutes with Windows Task Scheduler): only for failures marked `retryable`
  (connection refused / name not found = it never reached the provider, and HTTP 429), at most **3 attempts in total** per order. Invalid number, rejected key, unknown results: never retried automatically.
  In simulation mode the script sends nothing. No Celery, Redis or broker.
- **Manual retry**: *Retry SMS* on Order Details, Owner and Staff only (Tailors get 403). Two quick clicks send one text (the second finds a fresh `pending` row).

## 7. Who sees what

Order Details (Owner and Staff) shows the status. Tailors cannot open that page, cannot retry, and never see customer phone numbers or SMS text.
The API key is read only from the environment, never shown, never stored, and removed from saved error text.

## 8. One real test message (do this once, with your own phone)

1. Create a Semaphore account, buy the smallest credit pack, copy your API key.
2. In `.env` set `SMS_MODE=live`, `SEMAPHORE_API_KEY=...`, and `SMS_ALLOWED_RECIPIENTS=09XXXXXXXXX` (your own number).
3. `python scripts/send_test_sms.py 09XXXXXXXXX` → type `yes`. It prints the provider's answer; `accepted` means Semaphore took it. Check your phone.
   This also confirms the number format. Uses one credit and does not touch the database.
4. Optional end-to-end test: make a customer with **your own** number, create an order, mark it Ready. Order Details should say *SMS accepted by provider*.
5. Afterwards set `SMS_MODE=simulation` again. Never put real keys in files you share or commit.

Seeded demo customers have fake numbers. They must never be texted: keep `SMS_ALLOWED_RECIPIENTS` set while any demo data exists.

## 9. Database change

Migration `database/migrations/003_pickup_sms.sql` (see `docs/DATABASE-SETUP.md`): adds `message_text` and `retryable` to the existing `notification_logs`
and lets `recipient` be empty. No new table, no rows touched.
