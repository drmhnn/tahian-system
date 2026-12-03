# Manual checklist (about 20 minutes, on your PC and phone)

Run the app with `DEMO_DATE=2026-10-28` for these steps. Tick each box.

**Setup**
- [ ] Migration 002 and 002_verify.sql ran: every row PASS. `python scripts/check_setup.py` says "three stages … OK".
- [ ] `python app.py` starts; http://127.0.0.1:5000 shows the login page.
- [ ] `python -m pytest` passes on your PC (this proves the real psycopg driver works).

**Owner (`demo_owner`)**
- [ ] Kanban shows exactly three columns: In Progress, Ready for Pickup, Claimed. No Cutting/Sewing/Fitting anywhere.
- [ ] In Progress: ORD 1042 (Rush) is first. Drag a card from In Progress to Ready for Pickup; it stays there after refresh.
- [ ] Change tailor on a card (Owner only). Unassigned works.
- [ ] Mark an unpaid order claimed: the warning appears; confirm; the order is Claimed and still shows its balance.
- [ ] Manage Tailors: add a tailor, deactivate it; it no longer appears in the assign list; old orders keep its name.

**Staff (`demo_staff`)**
- [ ] Customers → Add Customer: after saving you land on the new profile. Add measurements, change one number, see both versions in history.
- [ ] New Order from the profile, and New Order → Register new customer: the new customer is selected and the form keeps what you typed.
- [ ] Order with quantity 3, Rush ticked, due date before today is refused; due date today works; "Leave unassigned" works.
- [ ] Record a partial payment, then the rest: balance goes to ₱0.00; paying more than the balance is refused.
- [ ] Order Details has no way to undo a claim (Owner only). Staff has no Change tailor control.
- [ ] Job slip: Print preview fits one page, shows notes and payment info, and the QR box says "not available yet".
- [ ] Inventory: Add Material (check the two labels), Restock, Adjust with a reason, Low Stock Only filter, History link. Quantity 0 = red Out of Stock; at or below minimum = amber Low Stock.

**Tailor (`demo_tailor`)**
- [ ] Only this tailor's orders appear. Customers, Inventory, Payments, Reports pages are refused (403).
- [ ] "Mark Ready for Pickup" works on an In Progress order. There is no claim button.

**Phone** (same Wi-Fi: `flask --app app run --host 0.0.0.0`, then http://YOUR-PC-IP:5000; only on a trusted network)
- [ ] Tailor workspace is readable and the button is easy to tap. Menu opens. No sideways scrolling on Orders, Kanban, Inventory.
