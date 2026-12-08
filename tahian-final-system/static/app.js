// TahiAN's shared browser code. The Flask server checks every value and permission; this file only helps the person fill in forms.

function csrfToken() {
  return document.querySelector('meta[name="csrf-token"]').content;
}

// Opens a page the way a sidebar link does: HTMX replaces only #page and updates the address bar (see layout.html).
// push = false loads the page again without adding a Back entry (used to refresh the page we are already on).
function visit(url, push = true) {
  htmx.ajax('get', url, { source: '#shell', push: String(push) });
}

// A table row with data-href opens that address when clicked (Dashboard, Orders, Customers, Customer Profile).
// Clicks on a link, button or form control inside the row keep their own job.
document.addEventListener('click', (event) => {
  const row = event.target.closest('tr[data-href]');
  if (row && !event.target.closest('a, button, input, select, label')) visit(row.dataset.href);
});

// Data-entry pop-ups (modal(..., entry=true) in _macros.html) remember that something was typed in them. Closing such a
// pop-up with Escape, Cancel or X then asks first; an untouched pop-up, and every other dialog, closes at once.
function mayClose(from) {
  const dialog = from.closest('[data-entry]');
  return !dialog || !dialog.dataset.typed || confirm('Close without saving? What you typed will be lost.');
}

// Sends a pop-up form. The server answers with JSON: 422 with a message per field, 409 with possible duplicate
// customers, or { ok: true, redirect: '...' }. Returns that answer when it was saved, otherwise null.
// `scope` is the pop-up's Alpine state (it needs saving, errors and message).
async function sendForm(scope, url, form) {
  if (scope.saving) return null;
  scope.saving = true;
  scope.errors = {};
  scope.message = '';
  let status = 0;
  let data = {};
  try {
    const response = await fetch(url, { method: 'POST', body: new FormData(form), headers: { 'X-CSRF-Token': csrfToken() } });
    status = response.status;
    data = await response.json();
  } catch (error) {
    data = { message: 'The server could not save this. Please try again.' };
  }
  scope.saving = false;
  if (status === 422) scope.errors = data.errors || {};
  else if (status === 409) scope.duplicates = data.duplicates;
  else if (!data.ok) scope.message = data.message || 'This could not be saved. Please try again.';
  else return data;
  return null;
}

// Alpine state for the garment picker and measurement boxes (Customer Profile pop-up and Create Order).
//   garments: { 'Polo': 'upper', ... }   fieldSets: { upper: [['shoulder', 'Shoulder'], ...], ... }
function measurementForm(garments, fieldSets, saveUrl) {
  return {
    open: false, saving: false, errors: {}, message: '',
    records: [],          // the customer's saved measurements (Create Order loads them)
    garment: Object.keys(garments)[0], customName: '', customCategory: '', values: {},
    get category() { return this.garment === 'Other / Custom' ? (this.customCategory || 'upper') : garments[this.garment]; },
    get fields() { return fieldSets[this.category]; },
    // Fill the boxes from a saved record, or empty them.
    fillFrom(record) {
      const filled = {};
      this.fields.forEach(([column]) => { filled[column] = record ? (record.values[column] || '') : ''; });
      this.values = filled;
    },
    // The garment changed: use a saved record for it, if there is one.
    garmentChanged() {
      const name = (this.garment === 'Other / Custom' ? this.customName : this.garment).trim().toLowerCase();
      this.fillFrom(this.records.find((r) => r.garment.toLowerCase() === name && !r.size) || null);
    },
    // Put a saved record (garment, template and numbers) into the form, or start empty.
    useRecord(record) {
      const standard = record && Object.prototype.hasOwnProperty.call(garments, record.garment);
      this.garment = !record ? Object.keys(garments)[0] : (standard ? record.garment : 'Other / Custom');
      this.customName = record && !standard ? record.garment : '';
      this.customCategory = record && !standard ? record.category : '';
      this.fillFrom(record);
    },
    show(record) {
      this.errors = {};
      this.message = '';
      this.useRecord(record);
      this.open = true;
    },
    async save(form) {
      const data = await sendForm(this, saveUrl, form);
      if (data) visit(data.redirect);
    },
  };
}

// The search box in the header. The server decides what this person may find; this code only shows the answer.
// Names typed by staff are shown with x-text (plain text, never as HTML).
function globalSearch() {
  let latest = 0;     // numbers each request, so a slow old answer cannot replace a newer one
  let timer = null;   // waits a moment after the last key before asking the server
  return {
    text: '', groups: [], note: '', isOpen: false, active: -1,
    get flat() { return this.groups.flatMap((group) => group.items); },
    typed() { clearTimeout(timer); timer = setTimeout(() => this.find(), 200); },
    // Ctrl+K (Windows) or Cmd+K (Mac) jumps to the box. preventDefault stops the browser's own Ctrl+K action.
    shortcut(event) {
      if (event.key.toLowerCase() !== 'k' || !(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) return;
      event.preventDefault();
      this.$refs.box.focus();
      this.$refs.box.select();
    },
    close() { clearTimeout(timer); latest++; this.isOpen = false; this.active = -1; },
    async find() {
      clearTimeout(timer);
      const text = this.text.trim();
      if (text === '') { this.close(); return; }
      const mine = ++latest;
      try {
        const response = await fetch('/search.json?q=' + encodeURIComponent(text), { headers: { Accept: 'application/json' } });
        const data = await response.json();
        if (mine !== latest) return;
        this.groups = data.groups;
        this.note = data.short ? 'Type at least 2 characters to search.' : (data.groups.length === 0 ? 'Nothing matches "' + text + '".' : '');
      } catch (problem) {
        if (mine !== latest) return;
        this.groups = [];
        this.note = 'Search is not available right now. Try again.';
      }
      this.active = -1;
      this.isOpen = true;
    },
    move(step) {
      if (!this.isOpen) { this.find(); return; }
      const count = this.flat.length;
      if (count) this.active = this.active === -1 ? (step === 1 ? 0 : count - 1) : (this.active + step + count) % count;
    },
    // The header stays on the page, so the panel is closed and emptied before the new page is shown.
    open(url) { this.close(); this.text = ''; visit(url); },
    go(event) {
      const target = this.flat[this.active] || this.flat[0];
      if (this.isOpen && target) { event.preventDefault(); this.open(target.url); }
    },
  };
}
