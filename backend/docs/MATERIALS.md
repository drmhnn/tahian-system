# Material allocation and deduction (SRS FR-13) — pending confirmation

**Not implemented in Phase 4, on purpose.** The documents (SRS, Week 3 Agile document, diagrams) say stock should be checked and reduced when an order is assigned,
but they do not give the rules, and inventing consumption numbers would corrupt your stock figures.

## What exists
- `inventory_items` (quantity, unit, minimum), `stock_logs` (every change, who, why), and an unused table `order_materials` (`order_id`, `item_id`, planned quantity) from the schema.
- Stock changes are done by hand: Add, Restock, Adjust. Adjust → "Material Used" records usage manually. Stock can never go below 0.
- **Nothing is deducted by assigning a tailor.** Nothing was changed in Phase 4.

## Questions the client must answer first
1. Which materials does an order use: chosen per order, or fixed per garment type? (Fabric only, or also thread, buttons, zippers, interfacing?)
2. How much per garment: is there a table (for example Polo = 1.5 yards of fabric, 1 spool of thread, 6 buttons), or does the Owner type it in for every order? Units and decimals (yards, meters, pieces)?
3. For customer-supplied fabric or bulk school orders, is anything deducted?
4. **When** is it deducted: at assignment (as the SRS says), at Ready, or when staff confirm?
5. What if stock is not enough: block the assignment, warn and allow, or allow negative planned use?
6. If the order is reassigned to another tailor, does anything change? If the quantity of the order is edited, or the order is cancelled or corrected, is the stock returned?
7. Who may enter or change the quantities: Owner only, or Staff too?

## What can be built the moment these are answered
Fill `order_materials` per order, deduct inside one transaction that also writes `stock_logs` (reason "Material Used", with the order number), refuse when stock would go negative,
and reverse with a logged "Correction" entry. Purchasing, suppliers, bills of materials and material planning are out of scope.
