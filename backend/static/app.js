// TahiAN shared browser script. It only draws icons.
// Data, login and permissions are handled by the Flask server, not here.

// Each <i data-lucide="name"> placeholder is replaced with the matching Lucide SVG icon.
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

  document.querySelectorAll('i[data-lucide]').forEach(drawIcon);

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
