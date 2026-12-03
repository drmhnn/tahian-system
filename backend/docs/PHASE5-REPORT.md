# Phase 5 report: QR, navigation, final frontend refinements

Baseline: the clean Phase 4 ZIP (byte-identical to the tree I tested). Same stack, no new framework, no database change.

## 1. Dashboard corrections
- **Ready for Pickup**: each entry now links to `orders.detail` for **that** order (it used to go to the Orders list). The "View all" link to Orders is kept.
- **Recent Orders rows are clickable.** One shared handler in `app.js` for every `<tr data-href>` (Dashboard and Orders; Orders had its own copy, now removed). Rows show a pointer and hover; the ORD link stays a real link for the keyboard; clicks on links, buttons and form controls are not taken over.

## 2. QR generation and scanning
`segno` (small, pure Python, widely used) makes the QR as inline SVG: `helpers.qr_svg()`. The slip prints it with "Scan to open ORD n". Flow: print slip → tailor scans with the phone's normal camera → `/o/<id>` → sign in if needed (returns to the order through `safe_next_url`, local paths only) → Tailor lands on `/my-work/<id>`, Owner/Staff on Order Details → the tailor presses **Mark Ready for Pickup** (POST + CSRF to the existing `/orders/<id>/stage`) → `change_stage()` → Phase 4 SMS. Manual My Work workflow is unchanged. No in-browser scanner, QR module or mobile app.

## 3. Authorization and production integrity
The code holds only `APP_BASE_URL + /o/<id>`. Opening it never changes data. A Tailor can open the order only while it is **currently assigned to them** and not Claimed (403 otherwise, same answer for missing/foreign/claimed, so it does not reveal which). Reassignment moves access to the new tailor. A Ready order shows "On the pickup shelf" with no button; a repeated or stale POST is refused by `change_stage()` (stale `expected_stage`, request id), so there is never a second move or SMS. Owner/Staff keep their normal Order Details controls.

## 4. APP_BASE_URL
`.env`: `APP_BASE_URL=http://127.0.0.1:5000` (default; same computer only), `http://<PC address>:5000` (trusted Wi-Fi), `https://shop-domain` (deployed). Must start with `http://` or `https://`; the app stops at start-up otherwise. It is never built from the request's Host header (a test sends forged Host/X-Forwarded headers and checks the code is unchanged; a second test checks the source does not use `request.host`/`host_url`/`url_root`). Details: `docs/QR.md`.

## 5. Smartphone testing (instructions only; NOT performed)
`docs/QR.md`: find the PC address with `ipconfig`, set `APP_BASE_URL`, run `flask --app app run --host 0.0.0.0` **without** `--debug`, allow port 5000 for Private networks only, remove the rule afterwards; no public tunnel. **I did not test a real phone or camera.** What I did: opened the slip in headless Chromium, decoded the QR from the print render (`http://127.0.0.1:5000/o/1042`), and followed the scan path in a phone-sized headless window.

## 6. Navigation blinking: investigation and solution
Measured with Playwright/Chromium, CDP screencast, 4x CPU slowdown, every sidebar page:
- **Cause 1 (main):** icons were empty `<i>` boxes until the deferred `app.js` ran; in about half of the slowed navigations the first painted frame had **no icons at all**.
- **Cause 2 (minor):** fonts used `font-display: swap`, so the first frames could show the fallback font.
- Checked and **not** the cause: sidebar/header layout (identical in every frame), CSS loading (small, cached, `?v=mtime`), Alpine start-up, charts, caching headers (HTML `no-store` is intentional for signed-in pages), page background (the `html` background already matches the canvas), modals.
- **Fix, kept simple:** `icons.py` fills the icons into the HTML on the server (`after_request`, 50 icon drawings copied from the vendored Lucide file); `app.js` now only draws icons still empty (unknown names, icons Alpine adds later); fonts are preloaded and use `font-display: block`.
- **Result (same probe, Phase 4 vs Phase 5):** first frame with empty icons: about half of navigations → 0; frames where sidebar/header looked like neither old nor new page: 14 → 0 across 9 navigations. Headless Chromium only.
- **HTMX not used**: not needed once the measured causes were removed, and it would add risk to forms, CSRF, modals, charts, Kanban and printing.
- Moving script tags to the end of `<body>` was tried and did not help, so it was reverted.

## 7. Remaining navigation limitations
Each click is still a normal full page load, so a very slow device or network can still show a brief white moment between pages (the canvas colour is already set to reduce it). I cannot claim "zero blinking": it was measured only in headless Chromium, not on your devices. If you still see it, tell me the browser/device and page pair.

## 8. Frontend refinements
Checked in screenshots (Dashboard, Create Order, Reports, Orders, Inventory): the palette, a faint linen weave on the workspace only (`.workspace`), a solid white top bar, solid form-section headers with neutral dividers, neutral charcoal semibold table headings on a pale grey bar, unchanged Reports card colours, red/amber inventory states, Plus Jakarta Sans/Inter. These were already correct from earlier phases, so **no visual change was needed** apart from the font loading above.

## 9. Job slip and print
Compact A5 portrait: logo, shop, ORD number (+ RUSH), QR, garment, quantity, dates, customer/tailor, measurements, instructions, payment, "present this slip" line. Print CSS hides the app chrome. Print emulation to PDF in headless Chromium gave **one A5 page** for a Rush order and an ordinary order. **No physical printer test.** A very long measurement list or note could still need a second page.

## 10. Files
See `docs/CHANGES.md` (Phase 5 section). New: `icons.py`, `tests/test_qr.py`, `tests/test_icons.py`, `docs/QR.md`, this report. Removed: none.

## 11. Dependencies
New: `segno>=1.6,<2` (`pip install -r requirements.txt`). Existing: Flask, psycopg 3. The build environment could not install `segno`; a small stand-in with the same calls was used for tests, so **the real package's output is untested here** (its documented `make_qr` and `svg_inline` are what the code uses).

## 12. Database
No migration. Do not drop or reseed. `verify.sql` 29 PASS and `003_verify.sql` 10 PASS (run on the test database after the tests).

## 13. Tests actually run
- **pytest, 218 passed** (Phase 4: 194): real PostgreSQL 16 (substitute for your Windows install), Flask test client, psycopg libpq stand-in and segno stand-in.
- Headless Chromium (desktop and 390/375 px): 19/19 browser checks (no empty icons on 8 pages, row click, ID link, Back/Forward/Refresh, Ctrl+K, Add Customer window, chart, Kanban, no overflow, no console errors); QR scan path 7/7; navigation frame analysis (above); print emulation to PDF.
- `check_css_classes.py`: 0 missing. Compile check passed.
- **Not run:** real smartphone/camera, physical print, real Chrome/Edge/Safari on your PC, the real `segno` and `psycopg`, live SMS, HTTPS deployment.

## 14. Source line counts (same method as before: non-test `.py` incl. scripts, `templates/*.html`, `static/app.js`, `database/**/*.sql`; generated CSS, libraries and tests excluded)
| | Phase 3 | Phase 4 | Phase 5 |
|---|---|---|---|
| Python | 2463 | 2822 | 2943 |
| HTML templates | 2659 | 2757 | 2769 |
| JavaScript | 159 | 166 | 175 |
| SQL | 532 | 585 | 585 |
| **Total** | 5813 | 6330 | **6472** |
| Tests (separate) | 1531 | 2169 | 2434 |
`icons.py` is 70 lines but it is data (50 icon drawings), not logic.

## 15. For Phase 6 (comment cleanup, simplification)
- `icons.py` duplicates drawings that already ship in the vendored Lucide file; acceptable for no-flash pages, but the list must be extended when a template uses a new icon (`tests/test_icons.py` fails if one is missing).
- `tailor_work.html` is now used for both the list and one order (`single` flag); check it still reads simply.
- Some Phase 4 comments are long; trim them. `app.py`'s `python app.py` starts debug mode: fine locally, never with `--host 0.0.0.0`.
- The two CSS files had `font-display` edited by hand (no Tailwind rebuild possible here); a rebuild on your PC gives the same result.

## 16. Unresolved and deployment limits
Material allocation/deduction (client rules), real SMS provider verification, full offline mode, HTTPS hosting and a fixed `APP_BASE_URL`, real-device QR/print checks, tidy removal of demo accounts. A printed QR stops working for a tailor after reassignment; if the client wants slips to work for whoever holds them, that is a policy decision.
