# Offline sync (SRS FR-12 / NFR-05 / AC-04.2)

**Requirement as written:** a Tailor can update a stage while the connection is poor or lost; the update waits on the device and is sent automatically
when the connection returns, without creating duplicates.

## What Phase 4 implements (minimal and safe)

Only the Tailor's one action, **Mark Ready for Pickup**, on the My Work page (`templates/tailor_work.html`, `tailorQueue()`):

1. The tap is sent to the normal `/orders/<id>/stage` address (asking for a JSON answer).
2. If the phone is offline or the request cannot reach the server, the tap is **queued** in that browser (`localStorage`) and the card says
   **"Waiting to sync. Not saved yet."** It is never shown as saved while the server has not answered.
3. When the connection returns (the browser's `online` event), or the page is opened again, or the tailor taps *Try now*, queued taps are sent oldest first.
4. The server decides again, exactly as for a normal tap: permission (own order only), stage check, repeat check by `request_id`.
   - `ok` / `duplicate` → saved; the page reloads. A repeat can never move or text twice.
   - `stale` (someone else already changed the order) / `denied` / `missing` → **not applied**; the card shows the reason and the queue entry is dropped.
   - Not signed in any more → stays queued with "Please sign in again"; it syncs after sign-in (the queue is kept per user).
5. Stored in the browser: **only** order number, request id and expected stage. No names, phone numbers, measurements or prices.

Tests: `tests/test_offline.py` (server rules) and a headless-browser run (tap offline → banner → reconnect → saved, queue empty, only ids stored).

## What it does NOT do (needs your adviser's / client's approval before building)

- **No offline page loading.** The My Work page must already be open when the signal drops. Opening the site with no signal needs a service worker + caching (a PWA).
- No other offline actions (payments, customers, inventory, other stage moves).
- No background sync while the browser is closed: the queue is sent the next time My Work is opened online.
- Clearing browser data on that phone removes unsent taps.
- Not a full offline-first app, no local database, no sync engine.

**Decision needed:** is "the page is already open, the tap is kept and sent later" enough for the project, or does the client want a full installable offline app (service worker, cached pages)?
Until you decide, this requirement is **partly implemented**, not complete.
