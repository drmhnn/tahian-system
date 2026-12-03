# TahiAN database setup (three-stage workflow)

Always select **`tahian_db`** in pgAdmin 4 (right-click `tahian_db` → Query Tool) before running a script. Open a script with the
Open File button, press **F5** with nothing selected, and read the Messages / Data Output tabs. Nothing here drops or reseeds the database.

## Phase 5: no database change

The QR code needs no table or column (it holds only the web address of an order). Nothing to run; do not drop or reseed `tahian_db`. `database/verify.sql` (29 PASS) and `003_verify.sql` (10 PASS) are unchanged.

## Phase 4: one small migration (003, pickup SMS)

Run on your existing `tahian_db` (back up first if you like). **Nothing is dropped, deleted or reseeded; no SMS is created for existing orders.**
1. Open `database/migrations/003_pickup_sms.sql` in a Query Tool on `tahian_db`, run it once (F5). Safe to run twice (it prints a "skipping" notice).
   It adds `message_text` and `retryable` to `notification_logs` and lets `recipient` be empty.
2. Open `database/migrations/003_verify.sql`, run it: all **10** rows must say **PASS**. Then `database/verify.sql` still shows 29 PASS on the demo data
   (the row "Notification logs" counts 0 on a freshly seeded database; after you try the SMS feature it will say CHECK, which is expected).
3. `python scripts/check_setup.py` prints "Pickup SMS columns - OK".

A fresh install (section B) already contains these columns; migration 003 is then not needed (tested: a Phase 3 database + 003 has exactly the same
`notification_logs` structure as a fresh install).

## Phase 3: no database change

Phase 3 (Reports, global search, the seven corrections) uses the existing tables only. `stock_logs.reason` is free text (its only rule is "not empty"),
so the new adjustment reasons needed no constraint change and old stock log rows keep their old wording. Nothing to run.

## A. You already have `tahian_db` (your situation) — run only these two scripts

1. **Back up first (recommended):** right-click `tahian_db` → Backup… → Format "Custom" → save the file.
2. Open `database/migrations/002_three_stage_workflow.sql` in a Query Tool on `tahian_db`, run it once (F5).
   It runs in one transaction: it either fully works or changes nothing. It stops with a message if you are not in `tahian_db`,
   and it cancels itself if any row count (users, customers, orders, payments, history, stock) would change. Running it twice is safe.
   - Orders in Cutting / Sewing / Fitting become **In Progress**. Ready and Claimed stay as they are.
   - The old stage history is **kept**: times and users are unchanged, and the original detailed stage is stored in two audit-only
     columns (`legacy_previous_stage`, `legacy_new_stage`). The app never uses them as a stage. No history is invented.
3. Open `database/migrations/002_verify.sql` in a new Query Tool, run it. Every row of the result must say **PASS**
   (10 rows). The Messages tab then shows `PASS` notices from the "try to break it" tests (they are rolled back).
4. Optional: run `database/verify.sql`. On the demo data all **29** rows say PASS.
5. In PowerShell: `python scripts/check_setup.py` prints "Production workflow: three stages … OK".

If any row says CHECK, or you see an error, **send the exact text before running anything else**. If a Query Tool reports an aborted
transaction, run `ROLLBACK;` first.

Do **not** run `schema.sql` or `seed.sql` on this database.

## B. Brand-new empty database only (fresh install)

Create an empty database named `tahian_db`, then run in this order: `database/schema.sql`, `database/seed.sql`, `database/verify.sql`
(29 PASS). These files already contain the three-stage rules, so migration 002 is **not** needed. (Tested: a database built this way
has exactly the same structure as a migrated one.)

## Tables (short guide)

| Table | Purpose and key relationships |
|---|---|
| `users` | Login accounts. `role` is owner, staff or tailor. |
| `tailors` | The tailor roster. Optional `user_id` links a tailor to a login account. `is_active` hides a tailor from new assignments; old orders keep the name. |
| `customers` | Individual or bulk (school/company) customers. |
| `measurement_records` | Versioned measurements per customer and garment. A change inserts a NEW row and clears `is_current` on the old one. Nothing is overwritten. |
| `orders` | One row per order. `customer_id`, optional `tailor_id` (NULL = unassigned), `measurement_id` (the exact version used), `stage` (in_progress / ready / claimed), `is_rush`, `due_date`, `claimed_date`, `quantity`, `total_price`. |
| `payments` | Every payment (`order_id`, amount, Cash/GCash, `payment_kind`, `recorded_by`). Balance = `total_price − SUM(payments.amount)`; it is never stored. |
| `order_stage_logs` | Every stage change: who, when, previous/new stage, unique `request_id` (repeat protection). Two `legacy_*` columns hold the pre-migration detailed stage (audit only). |
| `inventory_items` | Materials with `current_qty`, `min_threshold`, `unit`. Stock status is calculated: 0 = Out of Stock; above 0 and at or below minimum = Low Stock; above minimum = In Stock. |
| `stock_logs` | Every quantity change (initial / restock / adjust) with user, reason, time. A quantity and its log row are saved in one transaction. |
| `order_materials` | **Foundation only.** Planned link between an order and the material it uses. Nothing writes to it yet; stock is never deducted automatically (pending client rules: `docs/MATERIALS.md`). |
| `notification_logs` | Pickup SMS attempts, one row per attempt: `stage_log_id` (the Ready event it belongs to), `attempt_number`, `status` (pending / simulated / accepted / failed / unknown; `delivered` is reserved and never set), `recipient`, `message_text`, `provider_message_id`, `error_message`, `retryable`. Rules in `docs/SMS.md`. |

## Demo accounts

`demo_owner`, `demo_staff`, `demo_tailor`, `demo_tailor2`, password `TahiAN-demo-2026!` (local practice only; stored as salted hashes).
Disable them before real use (see README). Never send real SMS to the synthetic demo phone numbers.

## Expected demo results (with `DEMO_DATE=2026-10-28`)

5 customers, 5 orders, 5 payments, 8 inventory items, 3 tailor roster entries, 4 accounts. Active orders: 1041 (Ready), 1042 and 1043 (In Progress).
ORD 1043 price ₱2,800, paid ₱1,500, balance ₱1,300. Low Stock: Polyester Fabric, Sewing Thread, Shirt Buttons. Out of Stock: Zippers.
