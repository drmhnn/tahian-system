// TahiAN shared browser script: it draws icons and runs a few small helpers (postForm, measurementForm, globalSearch).
// Data, login and permissions are handled by the Flask server, not here.

// Each empty <i data-lucide="name"> placeholder is filled with the matching Lucide SVG icon.
document.addEventListener('DOMContentLoaded', () => {
  if (!window.lucide) return;

  function drawIcon(icon) {
    // "bar-chart-3" -> "BarChart3" (the name Lucide uses internally)
    const name = icon.dataset.lucide
      .split('-')
      .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
      .join('');
    const definition = lucide.icons[name];
    if (!definition) return;

    const svg = lucide.createElement(definition);
    svg.setAttribute('aria-hidden', 'true');
    icon.replaceChildren(svg);
  }

  // Most icons already arrive drawn from the server (icons.py). This draws only the empty ones.
  document.querySelectorAll('i[data-lucide]:empty').forEach(drawIcon);

  // Alpine can show or add icons later (menus, modals), so watch for new ones.
  const observer = new MutationObserver((changes) => {
    for (const change of changes) {
      if (change.type === 'attributes') {
        drawIcon(change.target);
      } else {
        change.addedNodes.forEach((node) => {
          if (!(node instanceof HTMLElement)) return;
          if (node.matches('i[data-lucide]')) drawIcon(node);
          node.querySelectorAll('i[data-lucide]').forEach(drawIcon);
        });
      }
    }
  });
  observer.observe(document.body, { subtree: true, childList: true, attributeFilter: ['data-lucide'] });
});


// A table row with data-href opens that address when clicked (Orders and Dashboard).
// Clicks on a link, button or form control keep their own job, so the order ID link still works from the keyboard.
document.addEventListener('click', (event) => {
  const row = event.target.closest('tr[data-href]');
  if (row && !event.target.closest('a, button, input, select, label')) window.location.href = row.dataset.href;
});


// ---------------------------------------------------------------- shared helpers for forms

// Sends a form to the server (with the CSRF token) and returns { status, data }.
// Used by the Add Customer, Edit Customer and Measurement pop-ups.
async function postForm(url, formData) {
  const token = document.querySelector('meta[name="csrf-token"]').content;
  const response = await fetch(url, { method: 'POST', body: formData, headers: { 'X-CSRF-Token': token } });
  let data = {};
  try { data = await response.json(); } catch (error) { data = { ok: false, message: 'The server could not save this. Please try again.' }; }
  return { status: response.status, data: data };
}

// Alpine state for the garment picker and measurement boxes (profile pop-up and Create Order).
//   garments:  { 'Polo': 'upper', ... }     fieldSets: { upper: [['shoulder', 'Shoulder'], ...], ... }
//   saveUrl:   where the profile pop-up posts the numbers (Create Order does not use it).
function measurementForm(garments, fieldSets, saveUrl) {
  return {
    open: false, saving: false, errors: {}, message: '',
    records: [],          // the customer's saved measurements (Create Order fills this)
    garment: Object.keys(garments)[0],
    customName: '',
    customCategory: '',
    values: {},
    // The measurement template (upper / lower / both) for the chosen garment.
    get category() {
      return this.garment === 'Other / Custom' ? (this.customCategory || 'upper') : garments[this.garment];
    },
    get fields() { return fieldSets[this.category]; },
    // Fill the boxes from a saved record, or clear them.
    fillFrom(record) {
      const filled = {};
      this.fields.forEach(([column]) => { filled[column] = record ? (record.values[column] || '') : ''; });
      this.values = filled;
    },
    // Garment (or custom name) changed: fill the boxes from a matching saved record, if there is one.
    garmentChanged() {
      const name = (this.garment === 'Other / Custom' ? this.customName : this.garment).trim().toLowerCase();
      const hit = this.records.find((r) => r.garment.toLowerCase() === name && !r.size);
      this.fillFrom(hit || null);
    },
    // Put a saved record (garment, template and numbers) into the form.
    useRecord(record) {
      if (record) {
        const standard = Object.prototype.hasOwnProperty.call(garments, record.garment);
        this.garment = standard ? record.garment : 'Other / Custom';
        this.customName = standard ? '' : record.garment;
        this.customCategory = standard ? '' : record.category;
      } else {
        this.garment = Object.keys(garments)[0]; this.customName = ''; this.customCategory = '';
      }
      this.fillFrom(record);
    },
    // Open the pop-up, optionally pre-filled from a saved record (the Update buttons).
    show(record) {
      this.errors = {}; this.message = '';
      if (record) {
        const standard = Object.prototype.hasOwnProperty.call(garments, record.garment);
        this.garment = standard ? record.garment : 'Other / Custom';
        this.customName = standard ? '' : record.garment;
        this.customCategory = standard ? '' : record.category;
        this.fillFrom(record);
      } else {
        this.garment = Object.keys(garments)[0]; this.customName = ''; this.customCategory = ''; this.fillFrom(null);
      }
      this.open = true;
    },
    async save(form) {
      if (this.saving) return;
      this.saving = true; this.errors = {}; this.message = '';
      const result = await postForm(saveUrl, new FormData(form));
      this.saving = false;
      if (result.status === 422) { this.errors = result.data.errors || {}; return; }
      if (!result.data.ok) { this.message = result.data.message || 'The measurements could not be saved.'; return; }
      window.location.assign(result.data.profile_url);
    },
  };
}

// Global search box in the header. The server decides what this person may find; this code only shows the answer.
// Result names are typed by staff, so they are shown with x-text (plain text, never as HTML).
function globalSearch() {
  let latest = 0;                                             // numbers the requests so a slow old answer cannot replace a newer one
  let timer = null;                                           // waits a moment after the last key before asking the server
  return {
    text: '', groups: [], note: '', isOpen: false, active: -1,
    get flat() { return this.groups.flatMap((group) => group.items); },      // all results in one list, for the arrow keys
    typed() { clearTimeout(timer); timer = setTimeout(() => this.find(), 200); },
    // Ctrl+K (Windows/Linux) or Cmd+K (Mac) jumps to the search box. preventDefault stops the browser's own Ctrl+K action.
    shortcut(event) {
      if (event.key.toLowerCase() !== 'k' || !(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) return;
      event.preventDefault();
      this.$refs.box.focus();
      this.$refs.box.select();
    },
    close() { clearTimeout(timer); latest++; this.isOpen = false; this.active = -1; },     // also forgets a search that is still waiting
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
        this.note = data.short ? 'Type at least 2 characters to search.' : (data.groups.length === 0 ? 'No customers, orders or materials match "' + text + '".' : '');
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
    go(event) {
      const target = this.flat[this.active] || this.flat[0];
      if (this.isOpen && target) { event.preventDefault(); window.location.assign(target.url); }
    },
  };
}
