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

**Phase 3 additions**
- [ ] Kanban: typing in the search box filters the cards at once (no Enter); clearing it brings them back; it also works after choosing a tailor chip. Drag a card to the next column.
- [ ] Kanban order: Rush cards first in In Progress and Ready, then earliest due date. Claimed: newest claim first.
- [ ] Mark an unpaid order Claimed → warning → "Record payment first" opens Order Details with the Record Payment window already open and the right balance. Nothing is recorded or claimed until you press the button.
- [ ] Inventory: a new material appears at the top. Adjust: type a higher quantity → only increase reasons; a lower one → only decrease reasons.
- [ ] Staff can use "Assign tailor / Change tailor" (Kanban, Order Details, Create Order). A Tailor cannot. A Claimed order has no such control.
- [ ] Orders list: click anywhere on a row to open the order; the ORD link still works.
- [ ] Owner → Reports: Today, Last 7 Days, Last 30 Days, Custom. Wrong dates show a message. Export CSV opens in Excel with readable headings; a customer named like `=1+1` shows as text.
- [ ] Header search: type a customer, order number, material (Owner also a tailor). Arrow keys + Enter, Escape and clicking outside close it. As a Tailor you only find your own orders.

**Phone** (same Wi-Fi: `flask --app app run --host 0.0.0.0`, then http://YOUR-PC-IP:5000; only on a trusted network)
- [ ] Tailor workspace is readable and the button is easy to tap. Menu opens. No sideways scrolling on Orders, Kanban, Inventory.
