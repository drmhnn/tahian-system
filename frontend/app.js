// TahiAN shared application logic.
// Frontend demonstration only. Real authentication and authorization
// must be implemented on the server before deployment.

// ================================================================
// ROUTES AND SHARED SIDEBAR
// ================================================================

const TAHIAN_ROUTES = {
  dashboard: 'dashboard.html',
  orders: 'orders.html',
  create_order: 'create-order.html',
  order_details: 'order-detail.html',
  kanban: 'production-kanban.html',
  customers: 'customers.html',
  customer_profile: 'customer-profile.html',
  inventory: 'inventory.html',
  reports: 'reports.html',
  tailors: 'tailors.html'
};

const TAHIAN_LOGIN_PAGE = 'login.html';

const TAHIAN_NAV_ITEMS = [
  {
    key: 'dashboard',
    label: 'Home (Dashboard)',
    icon: 'home',
    indicator: true
  },
  {
    key: 'orders',
    label: 'Orders',
    icon: 'clipboard-list',
    pages: ['orders', 'order_details', 'create_order']
  },
  {
    key: 'kanban',
    label: 'Production Kanban',
    icon: 'kanban'
  },
  {
    key: 'customers',
    label: 'Customers',
    icon: 'users',
    pages: ['customers', 'customer_profile']
  },
  {
    key: 'inventory',
    label: 'Inventory',
    icon: 'box'
  },
  {
    key: 'reports',
    label: 'Reports',
    icon: 'bar-chart-3',
    ownerOnly: true
  },
  {
    key: 'tailors',
    label: 'Manage Tailors',
    icon: 'users-round',
    ownerOnly: true
  }
];

const TAHIAN_OWNER_ONLY_PAGES = TAHIAN_NAV_ITEMS
  .filter((item) => item.ownerOnly)
  .map((item) => item.key);

const TAHIAN_OWNER_ONLY_LINKS = TAHIAN_NAV_ITEMS
  .filter((item) => item.ownerOnly)
  .map((item) => item.label);

function tahianNavLinkHTML(item) {
  const pages = item.pages || [item.key];

  const active =
    '[' + pages.map((page) => "'" + page + "'").join(',') +
    '].includes(currentTab)';

  const ownerAttrs = item.ownerOnly
    ? ' x-cloak x-show="isOwner"'
    : '';

  const indicator = item.indicator
    ? `<span x-show="${active}" class="absolute left-1.5 top-3.5 h-4 w-0.5 rounded bg-onbrand"></span>`
    : '';

  return `
    <a href="#"${ownerAttrs}
       @click.prevent="currentTab = '${item.key}'; menu = false"
       class="relative flex h-11 items-center gap-3 rounded-lg px-3.5 transition"
       :class="${active} ? 'bg-brand font-semibold text-onbrand shadow-sm' : 'font-medium text-ink hover:bg-blush'"
       :aria-current="${active} ? 'page' : null">
      ${indicator}
      <span class="pl-1" :class="${active} ? 'text-onbrand' : 'text-brand'">
        <i class="h-[18px] w-[18px]" data-lucide="${item.icon}"></i>
      </span>
      ${item.label}
    </a>`;
}

function tahianSidebarHTML() {
  return `
    <!-- Mobile/tablet drawer backdrop -->
    <div x-cloak
         x-show="menu"
         @click="menu = false"
         class="fixed inset-0 z-30 bg-ink/40 backdrop-blur-[1px] lg:hidden"
         aria-hidden="true">
    </div>

    <!-- Sidebar -->
    <aside id="sidebar"
           class="fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 -translate-x-full flex-col border-r border-line bg-sidebar transition-transform duration-200 lg:static lg:z-auto lg:w-56 lg:translate-x-0 xl:w-60 print:hidden"
           :class="menu ? '!translate-x-0 shadow-xl' : ''">

      <div class="pointer-events-none absolute bottom-24 right-2.5 top-6 hidden w-px bg-[repeating-linear-gradient(to_bottom,#CBB7B7_0_4px,transparent_4px_12px)] lg:block"></div>

      <div class="flex h-16 shrink-0 items-center justify-between pl-5 pr-3 lg:h-[88px] lg:items-end lg:pb-3 lg:pl-6">
        <div class="flex items-center gap-2">
          <div class="grid h-8 w-8 place-items-center rounded-lg bg-brand text-onbrand">
            <i class="h-4 w-4" data-lucide="scissors"></i>
          </div>
          <span class="font-logo text-[28px] font-medium leading-none tracking-tight text-brand-deep">
            Tahi<span class="font-normal">AN</span>
          </span>
        </div>

        <button type="button"
                @click="menu = false"
                class="grid h-9 w-9 place-items-center rounded-lg text-muted hover:bg-blush lg:hidden"
                aria-label="Close menu">
          <i class="h-5 w-5" data-lucide="x"></i>
        </button>
      </div>

      <nav class="flex flex-col gap-1.5 overflow-y-auto px-3.5 pt-4 lg:pr-5 lg:pt-6"
           aria-label="Main">
        ${TAHIAN_NAV_ITEMS.map(tahianNavLinkHTML).join('')}
      </nav>
    </aside>`;
}

// Reusable sidebar component.
if (
  window.customElements &&
  !customElements.get('tahian-sidebar')
) {
  customElements.define(
    'tahian-sidebar',
    class extends HTMLElement {
      connectedCallback() {
        if (this.hasAttribute('data-ready')) return;

        this.setAttribute('data-ready', '');
        this.style.display = 'contents';
        this.innerHTML = tahianSidebarHTML();
      }
    }
  );
}

// ================================================================
// DEMO AUTHENTICATION
// ================================================================

const TAHIAN_DEMO_SESSION = 'tahian-demo-session';
const TAHIAN_DEMO_USER = 'tahian-demo-user';

// Demo accounts only.
const TAHIAN_DEMO_ACCOUNTS = {
  admin: {
    password: 'tahian123',
    role: 'Owner',
    name: 'Maria'
  },
  staff: {
    password: 'tahian123',
    role: 'Staff',
    name: 'James'
  }
};

// ================================================================
// SHARED TAILOR RECORDS
// ================================================================

const TAHIAN_TAILORS_KEY = 'tahian_demo_tailors';

const TAHIAN_DEFAULT_TAILORS = [
  {
    id: 'T-0001',
    name: 'Robert',
    contact: '',
    status: 'Active'
  },
  {
    id: 'T-0002',
    name: 'Ana',
    contact: '',
    status: 'Active'
  }
];

function tahianIsValidTailor(item) {
  return Boolean(
    item &&
    typeof item === 'object' &&
    typeof item.id === 'string' &&
    /^T-\d{4,}$/.test(item.id) &&
    typeof item.name === 'string' &&
    item.name.trim() !== '' &&
    (
      item.contact === undefined ||
      typeof item.contact === 'string'
    ) &&
    (
      item.status === 'Active' ||
      item.status === 'Inactive'
    )
  );
}

function tahianReadTailorStorage() {
  const defaults = TAHIAN_DEFAULT_TAILORS.map(
    (tailor) => ({ ...tailor })
  );

  let raw;

  try {
    raw = localStorage.getItem(TAHIAN_TAILORS_KEY);
  } catch (_) {
    return {
      tailors: defaults,
      damaged: true
    };
  }

  if (raw === null) {
    tahianSaveTailors(defaults);

    return {
      tailors: defaults,
      damaged: false
    };
  }

  let parsed;

  try {
    parsed = JSON.parse(raw);
  } catch (_) {
    return {
      tailors: defaults,
      damaged: true
    };
  }

  if (!Array.isArray(parsed)) {
    return {
      tailors: defaults,
      damaged: true
    };
  }

  const seenIds = new Set();
  const tailors = [];

  parsed.forEach((item) => {
    if (
      !tahianIsValidTailor(item) ||
      seenIds.has(item.id)
    ) {
      return;
    }

    seenIds.add(item.id);

    tailors.push({
      id: item.id,
      name: item.name.trim(),
      contact: item.contact || '',
      status: item.status
    });
  });

  return {
    tailors: tailors,
    damaged: tailors.length !== parsed.length
  };
}

function tahianGetTailors() {
  return tahianReadTailorStorage().tailors;
}

function tahianGetActiveTailors() {
  return tahianGetTailors().filter(
    (tailor) => tailor.status === 'Active'
  );
}

function tahianSaveTailors(tailors) {
  try {
    localStorage.setItem(
      TAHIAN_TAILORS_KEY,
      JSON.stringify(tailors)
    );

    return true;
  } catch (_) {
    return false;
  }
}

function tahianNextTailorId(tailors) {
  const highest = tailors.reduce((max, tailor) => {
    return Math.max(
      max,
      parseInt(tailor.id.slice(2), 10) || 0
    );
  }, 0);

  return 'T-' + String(highest + 1).padStart(4, '0');
}

// ================================================================
// SHARED ORDER RECORDS
// ================================================================

const TAHIAN_ORDERS_KEY = 'tahian_demo_orders';
const TAHIAN_ORDERS_BACKUP_KEY = 'tahian_demo_orders_backup';

const TAHIAN_OLD_STAGES_KEY =
  'tahian_demo_kanban_stages';

const TAHIAN_OLD_PAYMENTS_KEY =
  'tahian_demo_order_payments';

// Fixed reference date for the prototype.
const TAHIAN_DEMO_TODAY = '2026-10-28';

// Business date used when a payment or a claim is recorded.
// It is the demo reference date (not the live calendar), so new
// transactions always fall inside the demo reporting periods.
function tahianBusinessDate() {
  return TAHIAN_DEMO_TODAY;
}

// Adds (or subtracts) whole days to a YYYY-MM-DD date.
function tahianAddDays(iso, days) {
  const date = new Date(iso + 'T00:00:00Z');

  date.setUTCDate(date.getUTCDate() + days);

  return date.toISOString().slice(0, 10);
}

// "2026-10-28" -> "Oct 28, 2026"
function tahianFormatDate(iso) {
  const months = [
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'
  ];

  const parts = String(iso).split('-');

  if (parts.length !== 3) return '';

  return (
    months[Number(parts[1]) - 1] + ' ' +
    Number(parts[2]) + ', ' + parts[0]
  );
}

// "PHP 1,300" or "PHP 1,300.50"
function tahianFormatMoney(amount) {
  const n = Number(amount);

  return 'PHP ' + n.toLocaleString('en-US', {
    minimumFractionDigits: Number.isInteger(n) ? 0 : 2,
    maximumFractionDigits: 2
  });
}

const TAHIAN_ORDER_STAGE_KEYS = [
  'in_progress',
  'ready',
  'claimed'
];

// Original demo records.
// ORD 1043 now uses the correct shared customer ID and mobile.
const TAHIAN_ORDER_SEED = [
  {
    id: 'ORD 1043',
    customerId: 'C-0001',
    customer: 'Lance Sacay',
    greet: 'Lance',
    phone: '09271251255',
    garment: 'School Polo',
    tailorId: 'T-0001',
    orderDate: '2026-10-28',
    due: '2026-10-28',
    stage: 'in_progress',
    pay: 'Unpaid',
    total: 2800,
    paid: 1500,
    measurements: [
      ['Shoulder', 17],
      ['Chest', 38],
      ['Length', 28],
      ['Sleeve', 9]
    ],
    payments: []
  },
  {
    id: 'ORD 1042',
    customer: 'Maria Santos',
    greet: 'Maria',
    phone: null,
    garment: 'School Uniform',
    tailorId: 'T-0001',
    orderDate: null,
    due: '2026-10-28',
    stage: 'in_progress',
    pay: 'Unpaid',
    total: null,
    paid: null,
    measurements: [],
    payments: []
  },
  {
    id: 'ORD 1041',
    customer: 'Daniel Migz',
    greet: 'Daniel',
    phone: null,
    garment: 'School Uniform',
    tailorId: 'T-0002',
    orderDate: null,
    due: '2026-10-28',
    stage: 'ready',
    pay: 'Paid',
    total: null,
    paid: null,
    measurements: [],
    payments: []
  },
  {
    id: 'ORD 1040',
    customer: 'Jon Berd',
    greet: 'Jon',
    phone: null,
    garment: 'School Uniform',
    tailorId: 'T-0002',
    orderDate: null,
    due: '2026-10-20',
    stage: 'claimed',
    pay: 'Paid',
    total: null,
    paid: null,
    measurements: [],
    payments: []
  },
  {
    id: 'ORD 1039',
    customer: 'MSU IIT',
    greet: 'MSU IIT',
    phone: null,
    garment: 'PE Uniform × 30',
    tailorId: '',
    orderDate: null,
    due: '2026-10-05',
    stage: 'claimed',
    pay: 'Paid',
    total: null,
    paid: null,
    measurements: [],
    payments: []
  }
];

function tahianSeedOrders() {
  return JSON.parse(JSON.stringify(TAHIAN_ORDER_SEED));
}

function tahianReadJsonObject(key) {
  try {
    const parsed = JSON.parse(
      localStorage.getItem(key) || '{}'
    );

    return (
      parsed &&
      typeof parsed === 'object' &&
      !Array.isArray(parsed)
    )
      ? parsed
      : {};
  } catch (_) {
    return {};
  }
}

function tahianIsDate(text) {
  return (
    typeof text === 'string' &&
    /^\d{4}-\d{2}-\d{2}$/.test(text)
  );
}

function tahianIsAmount(value) {
  return (
    typeof value === 'number' &&
    isFinite(value) &&
    value > 0
  );
}

function tahianCleanOrder(item) {
  if (!item || typeof item !== 'object') return null;

  if (
    typeof item.id !== 'string' ||
    item.id.trim() === ''
  ) return null;

  if (
    typeof item.customer !== 'string' ||
    item.customer.trim() === ''
  ) return null;

  if (
    typeof item.garment !== 'string' ||
    item.garment.trim() === ''
  ) return null;

  if (!tahianIsDate(item.due)) return null;

  if (
    !TAHIAN_ORDER_STAGE_KEYS.includes(item.stage)
  ) return null;

  const money = (value) => (
    typeof value === 'number' &&
    isFinite(value) &&
    value >= 0
      ? value
      : null
  );

  return {
    id: item.id.trim(),
    customer: item.customer.trim(),

    greet:
      typeof item.greet === 'string' &&
      item.greet.trim() !== ''
        ? item.greet
        : item.customer.trim(),

    phone:
      typeof item.phone === 'string' &&
      item.phone.trim() !== ''
        ? item.phone
        : null,

    garment: item.garment.trim(),

    tailorId:
      typeof item.tailorId === 'string'
        ? item.tailorId
        : '',

    orderDate:
      tahianIsDate(item.orderDate)
        ? item.orderDate
        : null,

    due: item.due,
    stage: item.stage,

    pay:
      item.pay === 'Paid'
        ? 'Paid'
        : 'Unpaid',

    total: money(item.total),
    paid: money(item.paid),

    customerId:
      typeof item.customerId === 'string'
        ? item.customerId.trim()
        : '',

    notes:
      typeof item.notes === 'string'
        ? item.notes.trim()
        : '',

    payMethod:
      item.payMethod === 'Cash' ||
      item.payMethod === 'GCash'
        ? item.payMethod
        : '',

    measurements:
      Array.isArray(item.measurements)
        ? item.measurements
            .filter((m) =>
              Array.isArray(m) &&
              typeof m[0] === 'string' &&
              typeof m[1] === 'number'
            )
            .map((m) => [m[0], m[1]])
        : [],

    // Date the initial payment (the "paid" amount) was received.
    // null = unknown. Older orders stay null; nothing is guessed.
    // The method of the initial payment is "payMethod" above.
    paidDate:
      tahianIsDate(item.paidDate) &&
      money(item.paid) > 0
        ? item.paidDate
        : null,

    // Later payments. Older records only have an amount, so their
    // date and method stay unknown (null / '') instead of guessed.
    payments:
      Array.isArray(item.payments)
        ? item.payments
            .filter((p) =>
              p && tahianIsAmount(p.amount)
            )
            .map((p) => ({
              amount: p.amount,

              date:
                tahianIsDate(p.date)
                  ? p.date
                  : null,

              method:
                p.method === 'Cash' ||
                p.method === 'GCash'
                  ? p.method
                  : ''
            }))
        : [],

    // Date the order was handed to the customer. It only exists while
    // the order is Claimed, so a corrected (moved back) claim is not
    // counted. null = not claimed, or an older claim with no known date.
    claimedDate:
      item.stage === 'claimed' &&
      tahianIsDate(item.claimedDate)
        ? item.claimedDate
        : null,

    // Log of stage changes: [{ from, to, date }]. Newest last.
    stageHistory:
      Array.isArray(item.stageHistory)
        ? item.stageHistory
            .filter((h) =>
              h &&
              TAHIAN_ORDER_STAGE_KEYS.includes(h.from) &&
              TAHIAN_ORDER_STAGE_KEYS.includes(h.to)
            )
            .map((h) => ({
              from: h.from,
              to: h.to,
              date: tahianIsDate(h.date) ? h.date : null
            }))
            .slice(-50)
        : []
  };
}

// Preserve saved changes from older versions of the prototype.
function tahianFirstRunOrders() {
  const orders = tahianSeedOrders();

  const oldStages = tahianReadJsonObject(
    TAHIAN_OLD_STAGES_KEY
  );

  const oldPayments = tahianReadJsonObject(
    TAHIAN_OLD_PAYMENTS_KEY
  );

  orders.forEach((order) => {
    if (
      TAHIAN_ORDER_STAGE_KEYS.includes(
        oldStages[order.id]
      )
    ) {
      order.stage = oldStages[order.id];
    }

    const list = oldPayments[order.id];

    if (Array.isArray(list)) {
      order.payments = list
        .filter((p) =>
          p && tahianIsAmount(p.amount)
        )
        .map((p) => ({
          amount: p.amount
        }));
    }
  });

  return orders;
}

function tahianBackupBadOrders(raw) {
  try {
    if (
      localStorage.getItem(
        TAHIAN_ORDERS_BACKUP_KEY
      ) === null
    ) {
      localStorage.setItem(
        TAHIAN_ORDERS_BACKUP_KEY,
        raw
      );
    }
  } catch (_) {
    // Browser storage may be unavailable.
  }
}

function tahianReadOrderStorage() {
  let raw;

  try {
    raw = localStorage.getItem(TAHIAN_ORDERS_KEY);
  } catch (_) {
    return {
      orders: tahianFirstRunOrders(),
      damaged: true
    };
  }

  if (raw === null) {
    const first = tahianFirstRunOrders();

    tahianSaveOrders(first);

    return {
      orders: first,
      damaged: false
    };
  }

  let parsed;

  try {
    parsed = JSON.parse(raw);
  } catch (_) {
    tahianBackupBadOrders(raw);

    return {
      orders: tahianFirstRunOrders(),
      damaged: true
    };
  }

  if (!Array.isArray(parsed)) {
    tahianBackupBadOrders(raw);

    return {
      orders: tahianFirstRunOrders(),
      damaged: true
    };
  }

  const seenIds = new Set();
  const orders = [];

  parsed.forEach((item) => {
    const clean = tahianCleanOrder(item);

    if (!clean || seenIds.has(clean.id)) return;

    seenIds.add(clean.id);
    orders.push(clean);
  });

  const damaged = orders.length !== parsed.length;

  if (damaged) {
    tahianBackupBadOrders(raw);
  }

  if (orders.length === 0) {
    return {
      orders: tahianFirstRunOrders(),
      damaged: true
    };
  }

  // Correct the known original demo customer mismatch.
  // Preserve saved stages, payments and unrelated records.
  if (!damaged) {
    const order = orders.find(
      (item) => item.id === 'ORD 1043'
    );

    if (
      order &&
      order.customer === 'Lance Sacay' &&
      (
        !order.customerId ||
        order.customerId === 'C-0001'
      ) &&
      (
        order.phone === '09116912544' ||
        (
          order.phone === '09271251255' &&
          !order.customerId
        )
      )
    ) {
      const customer = tahianGetCustomer('C-0001');

      if (
        customer &&
        customer.name === 'Lance Sacay' &&
        customer.mobile === '09271251255'
      ) {
        const corrected = parsed.map((item) =>
          item.id === order.id
            ? {
                ...item,
                customerId: customer.id,
                phone: customer.mobile
              }
            : item
        );

        if (tahianSaveOrders(corrected)) {
          order.customerId = customer.id;
          order.phone = customer.mobile;
        }
      }
    }
  }

  return {
    orders: orders,
    damaged: damaged
  };
}

function tahianGetOrders() {
  return tahianReadOrderStorage().orders;
}

function tahianNormOrderId(text) {
  const cleaned = String(text)
    .toUpperCase()
    .replace(/[\s_-]+/g, '');

  return /^\d+$/.test(cleaned)
    ? 'ORD' + cleaned
    : cleaned;
}

function tahianGetOrder(id) {
  const key = tahianNormOrderId(id);

  if (key === '') return null;

  return tahianGetOrders().find(
    (order) => tahianNormOrderId(order.id) === key
  ) || null;
}

function tahianSaveOrders(orders) {
  try {
    localStorage.setItem(
      TAHIAN_ORDERS_KEY,
      JSON.stringify(orders)
    );

    return true;
  } catch (_) {
    return false;
  }
}

// Update only one order.
function tahianUpdateOrder(id, changes) {
  const stored = tahianReadOrderStorage();
  const key = tahianNormOrderId(id);

  const index = stored.orders.findIndex(
    (order) => tahianNormOrderId(order.id) === key
  );

  if (index === -1) return null;

  const updated = tahianCleanOrder({
    ...stored.orders[index],
    ...changes
  });

  if (!updated) return null;

  stored.orders[index] = updated;

  return {
    order: updated,
    saved: tahianSaveOrders(stored.orders)
  };
}

function tahianNextOrderId(orders) {
  const highest = orders.reduce((max, order) => {
    const match = /(\d+)\s*$/.exec(order.id);

    return Math.max(
      max,
      match ? parseInt(match[1], 10) : 0
    );
  }, 1000);

  return 'ORD ' + (highest + 1);
}

// Create Order uses this function.
function tahianAddOrder(details) {
  const stored = tahianReadOrderStorage();

  // The initial payment is only recorded when something was received.
  // It gets the business date and the chosen method. A zero down
  // payment has no date and no method.
  const hasDownPayment =
    typeof details.paid === 'number' &&
    details.paid > 0;

  const order = tahianCleanOrder({
    ...details,
    id: tahianNextOrderId(stored.orders),
    stage: 'in_progress',
    payments: [],
    paidDate: hasDownPayment ? tahianBusinessDate() : null,
    payMethod: hasDownPayment ? details.payMethod : '',
    claimedDate: null,
    stageHistory: []
  });

  if (!order) return null;

  stored.orders.unshift(order);

  return {
    order: order,
    saved: tahianSaveOrders(stored.orders)
  };
}

// Changes the production stage. Payments are never touched.
// Claim date rules (so reports never double count):
//   - Moving INTO Claimed from another stage saves the business date.
//   - Moving OUT of Claimed (a correction) removes the claim date, so
//     the invalidated claim is no longer counted. Claiming again later
//     saves a new date, and the order is still counted only once.
//   - Setting the stage it already has changes nothing.
// options.restore (demo board reset only): puts a claimed order back
// WITHOUT inventing a claim date.
function tahianSetOrderStage(id, stage, options) {
  if (
    !TAHIAN_ORDER_STAGE_KEYS.includes(stage)
  ) return null;

  const order = tahianGetOrder(id);

  if (!order) return null;

  const changes = { stage: stage };

  if (order.stage !== stage) {
    const today = tahianBusinessDate();
    const restore = Boolean(options && options.restore);

    changes.claimedDate =
      stage === 'claimed' && !restore
        ? today
        : null;

    changes.stageHistory = order.stageHistory.concat([
      { from: order.stage, to: stage, date: today }
    ]);
  }

  return tahianUpdateOrder(order.id, changes);
}

// Records a later payment with the business date and its method.
// method: 'Cash' or 'GCash'. Anything else is saved as "not recorded".
function tahianAddOrderPayment(id, amount, method) {
  const order = tahianGetOrder(id);

  if (
    !order ||
    !tahianIsAmount(amount)
  ) return null;

  return tahianUpdateOrder(order.id, {
    payments: order.payments.concat([
      {
        amount: amount,
        date: tahianBusinessDate(),
        method:
          method === 'Cash' || method === 'GCash'
            ? method
            : ''
      }
    ])
  });
}

function tahianClearOrderPayments(id) {
  return tahianUpdateOrder(id, {
    payments: []
  });
}

function tahianRoundMoney(amount) {
  return Math.round(amount * 100) / 100;
}

// Shared payment calculation.
function tahianOrderPayment(order) {
  if (
    typeof order.total === 'number' &&
    typeof order.paid === 'number'
  ) {
    const extra = tahianRoundMoney(
      order.payments.reduce(
        (sum, item) => sum + item.amount,
        0
      )
    );

    const paid = tahianRoundMoney(
      order.paid + extra
    );

    const balance = Math.max(
      tahianRoundMoney(order.total - paid),
      0
    );

    return {
      known: true,
      status: balance === 0 ? 'Paid' : 'Unpaid',
      total: order.total,
      paid: paid,
      balance: balance,
      settled: balance === 0,
      percent:
        order.total > 0
          ? Math.min(
              100,
              Math.round(paid / order.total * 100)
            )
          : 100
    };
  }

  if (order.pay === 'Paid') {
    return {
      known: false,
      status: 'Paid',
      total: null,
      paid: null,
      balance: 0,
      settled: true,
      percent: 100
    };
  }

  return {
    known: false,
    status: 'Unpaid',
    total: null,
    paid: null,
    balance: null,
    settled: false,
    percent: 0
  };
}

function tahianOrderDetailUrl(order) {
  return (
    TAHIAN_ROUTES.order_details +
    '?id=' +
    encodeURIComponent(order.id)
  );
}

// ================================================================
// REPORTING (used by Reports; Dashboard can reuse it later)
// ================================================================
//
// Nothing is stored separately. Every figure is worked out from the
// shared order records, so Reports always agrees with Orders and
// Order Details.
//
// Money received = recorded payments dated inside the period:
//   - the initial payment (order.paid, dated by order.paidDate)
//   - later payments (order.payments, each with its own date)
// An order's total price is never counted as money received, and a
// claimed order is not assumed to be paid.
//
// Unknown information is never guessed:
//   - A payment with no date cannot be placed in a period, so it is
//     left out of every period and listed as a limitation.
//   - A payment with no method counts in Total Collected only, not in
//     Cash or GCash.
//   - A claimed order with no claim date is left out of every period.
//
// Dates are YYYY-MM-DD text, and both ends of a period are included.

const TAHIAN_REPORT_RANGES = [
  {
    key: 'today',
    label: 'Today',
    days: 1,
    note: 'The demo reference date.'
  },
  {
    key: 'week',
    label: 'This Week',
    days: 7,
    note: 'The 7 days ending on the demo reference date (not a calendar week).'
  },
  {
    key: 'month',
    label: 'Last 30 Days',
    days: 30,
    note: 'The 30 days ending on the demo reference date.'
  }
];

// { key, label, days, note, start, end }. Both dates are included.
function tahianReportRange(key) {
  const found =
    TAHIAN_REPORT_RANGES.find((item) => item.key === key) ||
    TAHIAN_REPORT_RANGES[1];

  const end = tahianBusinessDate();

  return {
    key: found.key,
    label: found.label,
    days: found.days,
    note: found.note,
    start: tahianAddDays(end, 1 - found.days),
    end: end
  };
}

function tahianDateInRange(date, range) {
  return (
    tahianIsDate(date) &&
    date >= range.start &&
    date <= range.end
  );
}

// Every recorded payment as one flat list:
// { orderId, customer, kind, amount, date, method }
// kind: 'Initial' or 'Additional'. date: null when unknown.
// method: 'Cash', 'GCash' or '' when unknown.
// The initial payment lives in order.paid and later ones in
// order.payments, so a payment is never listed twice.
// Only orders with a recorded total and paid amount are included,
// the same rule tahianOrderPayment() uses.
function tahianPaymentTransactions(orders) {
  const list = [];

  orders.forEach((order) => {
    if (!tahianOrderPayment(order).known) return;

    if (order.paid > 0) {
      list.push({
        orderId: order.id,
        customer: order.customer,
        kind: 'Initial',
        amount: order.paid,
        date: order.paidDate,
        method: order.payMethod
      });
    }

    order.payments.forEach((payment) => {
      list.push({
        orderId: order.id,
        customer: order.customer,
        kind: 'Additional',
        amount: payment.amount,
        date: payment.date,
        method: payment.method
      });
    });
  });

  return list;
}

function tahianSumAmounts(list) {
  return tahianRoundMoney(
    list.reduce((sum, item) => sum + item.amount, 0)
  );
}

// Newest first. Same date: higher order number first.
function tahianNewestFirst(a, b) {
  if (a.date !== b.date) return a.date < b.date ? 1 : -1;

  const first = a.orderId || a.id;
  const second = b.orderId || b.id;

  return second.localeCompare(first, undefined, { numeric: true });
}

// Builds the whole report for one period key ('today', 'week', 'month').
function tahianBuildReport(rangeKey) {
  const range = tahianReportRange(rangeKey);
  const orders = tahianGetOrders();
  const allPayments = tahianPaymentTransactions(orders);

  // ----- money received in the period -----
  const payments = allPayments
    .filter((tx) => tahianDateInRange(tx.date, range))
    .sort(tahianNewestFirst);

  const cash = payments.filter((tx) => tx.method === 'Cash');
  const gcash = payments.filter((tx) => tx.method === 'GCash');
  const unclassified = payments.filter((tx) => tx.method === '');

  const undatedPayments = allPayments.filter(
    (tx) => !tahianIsDate(tx.date)
  );

  // ----- orders claimed in the period -----
  const claimedOrders = orders
    .filter(
      (order) =>
        order.stage === 'claimed' &&
        tahianDateInRange(order.claimedDate, range)
    )
    .map((order) => ({
      id: order.id,
      customer: order.customer,
      garment: order.garment,
      date: order.claimedDate
    }))
    .sort(tahianNewestFirst);

  const undatedClaims = orders.filter(
    (order) =>
      order.stage === 'claimed' &&
      !tahianIsDate(order.claimedDate)
  ).length;

  // One entry per day, oldest first, including days with no claims.
  const weekdays = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const byDay = [];

  for (let i = 0; i < range.days; i++) {
    const date = tahianAddDays(range.start, i);

    byDay.push({
      date: date,
      weekday: weekdays[new Date(date + 'T00:00:00Z').getUTCDay()],
      label: tahianFormatDate(date).replace(/, \d{4}$/, ''),
      count: claimedOrders.filter((item) => item.date === date).length
    });
  }

  // Counts ORDERS, not garments: an order of 30 uniforms counts once.
  const garmentMap = {};

  claimedOrders.forEach((item) => {
    const key = tahianNormalizeName(item.garment);

    if (!garmentMap[key]) {
      garmentMap[key] = { garment: item.garment, count: 0 };
    }

    garmentMap[key].count += 1;
  });

  const byGarment = Object.keys(garmentMap)
    .map((key) => garmentMap[key])
    .sort(
      (a, b) =>
        b.count - a.count ||
        a.garment.localeCompare(b.garment)
    )
    .map((item) => ({
      garment: item.garment,
      count: item.count,
      percent: Math.round(item.count / claimedOrders.length * 100)
    }));

  // ----- balances still to collect (all orders, right now) -----
  let knownBalance = 0;
  let knownCount = 0;
  let unknownCount = 0;
  let paidWithoutAmount = 0;

  orders.forEach((order) => {
    const pay = tahianOrderPayment(order);

    if (pay.settled) {
      if (!pay.known) paidWithoutAmount += 1;
      return;
    }

    if (typeof pay.balance === 'number') {
      knownBalance += pay.balance;
      knownCount += 1;
    } else {
      unknownCount += 1;
    }
  });

  return {
    range: range,

    collected: {
      total: tahianSumAmounts(payments),
      cash: tahianSumAmounts(cash),
      gcash: tahianSumAmounts(gcash),
      unclassified: tahianSumAmounts(unclassified),
      count: payments.length,
      cashCount: cash.length,
      gcashCount: gcash.length,
      unclassifiedCount: unclassified.length
    },
    payments: payments,

    claimed: {
      count: claimedOrders.length,
      orders: claimedOrders,
      byDay: byDay,
      byGarment: byGarment
    },

    outstanding: {
      knownBalance: tahianRoundMoney(knownBalance),
      knownCount: knownCount,
      unknownCount: unknownCount
    },

    limits: {
      undatedPaymentCount: undatedPayments.length,
      undatedPaymentAmount: tahianSumAmounts(undatedPayments),
      undatedClaimCount: undatedClaims,
      paidWithoutAmountCount: paidWithoutAmount
    }
  };
}

// Plain-language data limitations for the report (page and CSV).
function tahianReportNotes(report) {
  const notes = [];
  const limits = report.limits;

  const plural = (count, one, many) =>
    count + ' ' + (count === 1 ? one : many);

  if (limits.undatedPaymentCount > 0) {
    notes.push(
      plural(limits.undatedPaymentCount, 'earlier payment', 'earlier payments') +
      ' (' + tahianFormatMoney(limits.undatedPaymentAmount) + ' in total) ' +
      (limits.undatedPaymentCount === 1 ? 'has' : 'have') +
      ' no recorded date, so ' +
      (limits.undatedPaymentCount === 1 ? 'it is' : 'they are') +
      ' not included in any period.'
    );
  }

  if (report.collected.unclassifiedCount > 0) {
    notes.push(
      tahianFormatMoney(report.collected.unclassified) +
      ' received in this period has no payment method recorded. ' +
      'It is counted in Total Collected but not in Cash or GCash.'
    );
  }

  if (limits.paidWithoutAmountCount > 0) {
    notes.push(
      plural(limits.paidWithoutAmountCount, 'order is', 'orders are') +
      ' marked Paid, but no payment amount was recorded, so ' +
      (limits.paidWithoutAmountCount === 1 ? 'it is' : 'they are') +
      ' not included in the money received.'
    );
  }

  if (limits.undatedClaimCount > 0) {
    notes.push(
      plural(limits.undatedClaimCount, 'older claimed order', 'older claimed orders') +
      ' ' + (limits.undatedClaimCount === 1 ? 'has' : 'have') +
      ' no recorded claim date, so ' +
      (limits.undatedClaimCount === 1 ? 'it is' : 'they are') +
      ' not counted in any period.'
    );
  }

  return notes;
}

// One CSV value, escaped. Text that starts with = + - or @ gets a
// leading apostrophe so spreadsheet programs do not run it as a formula.
function tahianCsvCell(value) {
  let text = value === null || value === undefined ? '' : String(value);

  if (typeof value === 'string' && /^[=+\-@\t\r]/.test(text)) {
    text = "'" + text;
  }

  if (/[",\r\n]/.test(text)) {
    text = '"' + text.replace(/"/g, '""') + '"';
  }

  return text;
}

// The CSV text for a report. It uses the same report object the page
// shows, so the exported figures always match the screen.
function tahianReportCsv(report) {
  const rows = [];
  const add = function () { rows.push(Array.from(arguments)); };
  const blank = () => rows.push([]);
  const amount = (value) => Number(value).toFixed(2);

  const range = report.range;
  const money = report.collected;
  const claimed = report.claimed;
  const outstanding = report.outstanding;
  const methodText = (method) => method || 'Not recorded';

  add('TahiAN Sales and Production Report');
  add('Report', range.label);
  add('Date range', range.start + ' to ' + range.end + ' (both days included)');
  add('Period meaning', range.note);
  add('Demo reference date', range.end);

  blank();
  add('MONEY RECEIVED IN THIS PERIOD');
  add('Total Collected (PHP)', amount(money.total));
  add('Cash Received (PHP)', amount(money.cash));
  add('GCash Received (PHP)', amount(money.gcash));
  add('Payment method not recorded (PHP)', amount(money.unclassified));
  add('Number of payments', money.count);

  blank();
  add('PRODUCTION IN THIS PERIOD');
  add('Claimed Orders', claimed.count);

  if (range.days > 1) {
    blank();
    add('CLAIMED ORDERS PER DAY');
    add('Date', 'Day', 'Claimed Orders');
    claimed.byDay.forEach((day) => add(day.date, day.weekday, day.count));
  }

  blank();
  add('CLAIMED ORDERS BY GARMENT (orders, not garment quantities)');
  add('Garment', 'Claimed Orders', 'Share of claimed orders (%)');

  if (claimed.byGarment.length === 0) add('No claimed orders in this period');

  claimed.byGarment.forEach((item) => add(item.garment, item.count, item.percent));

  blank();
  add('PAYMENTS RECEIVED IN THIS PERIOD');
  add('Date', 'Order', 'Customer', 'Payment', 'Method', 'Amount (PHP)');

  if (report.payments.length === 0) add('No payments recorded in this period');

  report.payments.forEach((tx) => {
    add(tx.date, tx.orderId, tx.customer, tx.kind, methodText(tx.method), amount(tx.amount));
  });

  blank();
  add('CLAIMED ORDERS IN THIS PERIOD');
  add('Claim date', 'Order', 'Customer', 'Garment');

  if (claimed.orders.length === 0) add('No claimed orders in this period');

  claimed.orders.forEach((item) => add(item.date, item.id, item.customer, item.garment));

  blank();
  add('CURRENT OUTSTANDING BALANCES (all orders right now, not money collected in this period)');
  add('Known balance still to collect (PHP)', amount(outstanding.knownBalance));
  add('Orders with a known balance', outstanding.knownCount);
  add('Unpaid orders with an unknown balance', outstanding.unknownCount);

  blank();
  add('DATA LIMITATIONS');

  const notes = tahianReportNotes(report);

  if (notes.length === 0) add('None');

  notes.forEach((note) => add(note));

  return rows
    .map((row) => row.map(tahianCsvCell).join(','))
    .join('\r\n');
}

function tahianReportFileName(report) {
  return (
    'tahian-report-' +
    report.range.label.toLowerCase().replace(/[^a-z0-9]+/g, '-') +
    '-' + report.range.start + '-to-' + report.range.end + '.csv'
  );
}

// ================================================================
// SHARED CUSTOMER RECORDS
// ================================================================

const TAHIAN_CUSTOMERS_KEY =
  'tahian_demo_customers';

const TAHIAN_CUSTOMERS_BACKUP_KEY =
  'tahian_demo_customers_backup';

const TAHIAN_CUSTOMER_SEED = [
  {
    id: 'C-0001',
    name: 'Lance Sacay',
    mobile: '09271251255',
    type: 'Individual',
    sizeBased: false,
    measurements: []
  },
  {
    id: 'C-0002',
    name: 'MSU IIT',
    mobile: '09121512616',
    type: 'Bulk',
    sizeBased: true,
    measurements: []
  },
  {
    id: 'C-0003',
    name: 'Jon Berd',
    mobile: '09682951862',
    type: 'Individual',
    sizeBased: false,
    measurements: []
  },
  {
    id: 'C-0004',
    name: 'Maria Santos',
    mobile: '09175550142',
    type: 'Individual',
    sizeBased: false,
    measurements: []
  },
  {
    id: 'C-0005',
    name: 'Daniel Migz',
    mobile: '09284410923',
    type: 'Individual',
    sizeBased: false,
    measurements: []
  }
];

function tahianNormalizeName(text) {
  return String(text == null ? '' : text)
    .toLowerCase()
    .replace(/\s+/g, ' ')
    .trim();
}

// Remove formatting and normalize Philippine mobile numbers.
function tahianNormalizeMobile(text) {
  let mobile = String(text == null ? '' : text)
    .replace(/[\s().-]/g, '');

  if (/^\+?639\d{9}$/.test(mobile)) {
    mobile = '0' + mobile.replace(/^\+?63/, '');
  }

  return mobile;
}

function tahianIsValidMobile(mobile) {
  return /^09\d{9}$/.test(mobile);
}

function tahianFormatMobile(mobile) {
  if (!tahianIsValidMobile(mobile)) {
    return mobile || '';
  }

  return (
    mobile.slice(0, 4) +
    ' ' +
    mobile.slice(4, 7) +
    ' ' +
    mobile.slice(7)
  );
}

// ----------------------------------------------------------------
// Measurement fields
// Same fields as create-order.html ("top" there is "upper" here).
// ----------------------------------------------------------------

const TAHIAN_MEASURE_SETS = {
  upper: {
    title: 'Upper body',
    labels: ['Shoulder', 'Chest', 'Length', 'Sleeve']
  },
  lower: {
    title: 'Lower body',
    labels: ['Waist', 'Hip', 'Length', 'Inseam']
  }
};

const TAHIAN_GARMENT_TYPES = [
  { name: 'School Uniform', set: 'upper' },
  { name: 'Barong', set: 'upper' },
  { name: 'Polo', set: 'upper' },
  { name: 'Pants', set: 'lower' },
  { name: 'Dress', set: 'upper' }
];

// A measurement saved from the customer profile is stored in
// customer.measurements:
// { id: 'M-0001', garment: 'Polo', category: 'upper',
//   date: '2026-10-28', source: 'profile',
//   values: [['Shoulder', 17], ['Chest', 38]] }
function tahianCleanMeasurementRecord(item) {
  if (!item || typeof item !== 'object') return null;

  if (
    typeof item.id !== 'string' ||
    !/^M-\d{4,}$/.test(item.id.trim())
  ) return null;

  if (
    typeof item.garment !== 'string' ||
    item.garment.trim() === ''
  ) return null;

  if (!TAHIAN_MEASURE_SETS[item.category]) return null;

  if (!tahianIsDate(item.date)) return null;

  const values = Array.isArray(item.values)
    ? item.values
        .filter((entry) =>
          Array.isArray(entry) &&
          typeof entry[0] === 'string' &&
          typeof entry[1] === 'number' &&
          isFinite(entry[1]) &&
          entry[1] > 0
        )
        .map((entry) => [entry[0], entry[1]])
    : [];

  if (values.length === 0) return null;

  return {
    id: item.id.trim(),
    garment: item.garment.trim(),
    category: item.category,
    date: item.date,
    source: 'profile',
    orderId:
      typeof item.orderId === 'string'
        ? item.orderId.trim()
        : '',
    values: values
  };
}

function tahianCleanMeasurementList(list) {
  if (!Array.isArray(list)) return [];

  const seenIds = new Set();
  const records = [];

  list.forEach((item) => {
    const clean = tahianCleanMeasurementRecord(item);

    if (!clean || seenIds.has(clean.id)) return;

    seenIds.add(clean.id);
    records.push(clean);
  });

  return records;
}

function tahianCleanCustomer(item) {
  if (!item || typeof item !== 'object') {
    return null;
  }

  if (
    typeof item.id !== 'string' ||
    !/^C-\d{4,}$/.test(item.id.trim())
  ) return null;

  if (
    typeof item.name !== 'string' ||
    item.name.trim() === ''
  ) return null;

  if (
    item.type !== 'Individual' &&
    item.type !== 'Bulk'
  ) return null;

  const rawMobile =
    typeof item.mobile === 'string'
      ? item.mobile.trim()
      : '';

  const mobile = tahianNormalizeMobile(rawMobile);

  return {
    id: item.id.trim(),
    name: item.name.trim(),

    mobile:
      tahianIsValidMobile(mobile)
        ? mobile
        : rawMobile,

    type: item.type,
    sizeBased: item.sizeBased === true,

    measurements:
      tahianCleanMeasurementList(item.measurements)
  };
}

function tahianBackupBadCustomers(raw) {
  try {
    if (
      localStorage.getItem(
        TAHIAN_CUSTOMERS_BACKUP_KEY
      ) === null
    ) {
      localStorage.setItem(
        TAHIAN_CUSTOMERS_BACKUP_KEY,
        raw
      );
    }
  } catch (_) {
    // Browser storage may be unavailable.
  }
}

function tahianReadCustomerStorage() {
  const defaults = JSON.parse(
    JSON.stringify(TAHIAN_CUSTOMER_SEED)
  );

  let raw;

  try {
    raw = localStorage.getItem(
      TAHIAN_CUSTOMERS_KEY
    );
  } catch (_) {
    return {
      customers: defaults,
      damaged: true
    };
  }

  if (raw === null) {
    tahianSaveCustomers(defaults);

    return {
      customers: defaults,
      damaged: false
    };
  }

  let parsed;

  try {
    parsed = JSON.parse(raw);
  } catch (_) {
    tahianBackupBadCustomers(raw);

    return {
      customers: defaults,
      damaged: true
    };
  }

  if (!Array.isArray(parsed)) {
    tahianBackupBadCustomers(raw);

    return {
      customers: defaults,
      damaged: true
    };
  }

  const seenIds = new Set();
  const customers = [];

  parsed.forEach((item) => {
    const clean = tahianCleanCustomer(item);

    if (!clean || seenIds.has(clean.id)) return;

    seenIds.add(clean.id);
    customers.push(clean);
  });

  const damaged =
    customers.length !== parsed.length;

  if (damaged) {
    tahianBackupBadCustomers(raw);
  }

  if (
    customers.length === 0 &&
    parsed.length > 0
  ) {
    return {
      customers: defaults,
      damaged: true
    };
  }

  return {
    customers: customers,
    damaged: damaged
  };
}

function tahianGetCustomers() {
  return tahianReadCustomerStorage().customers;
}

function tahianGetCustomer(id) {
  const key = String(id == null ? '' : id)
    .trim()
    .toUpperCase();

  if (key === '') return null;

  return tahianGetCustomers().find(
    (customer) =>
      customer.id.toUpperCase() === key
  ) || null;
}

function tahianSaveCustomers(customers) {
  try {
    localStorage.setItem(
      TAHIAN_CUSTOMERS_KEY,
      JSON.stringify(customers)
    );

    return true;
  } catch (_) {
    return false;
  }
}

function tahianNextCustomerId(customers) {
  const numberOf = (id) => {
    const match = /^C-(\d+)$/.exec(id || '');

    return match
      ? parseInt(match[1], 10)
      : 0;
  };

  let highest = customers.reduce(
    (max, customer) =>
      Math.max(max, numberOf(customer.id)),
    0
  );

  tahianGetOrders().forEach((order) => {
    highest = Math.max(
      highest,
      numberOf(order.customerId)
    );
  });

  return 'C-' + String(highest + 1).padStart(4, '0');
}

// Validate customer registration.
function tahianValidateCustomer(details) {
  const input = details || {};
  const type = input.type;

  const name = String(
    input.name == null ? '' : input.name
  )
    .trim()
    .replace(/\s+/g, ' ');

  const mobile = tahianNormalizeMobile(
    input.mobile
  );

  const errors = {};

  if (
    type !== 'Individual' &&
    type !== 'Bulk'
  ) {
    errors.type = 'Choose Individual or Bulk.';
  }

  if (name === '') {
    errors.name =
      type === 'Bulk'
        ? 'Enter the organization name.'
        : 'Enter the customer’s full name.';
  } else if (name.length > 80) {
    errors.name =
      'Use 80 characters or fewer.';
  }

  if (mobile === '') {
    errors.mobile =
      'Enter the mobile number.';
  } else if (/\D/.test(mobile)) {
    errors.mobile =
      'Use digits only. Spaces and dashes are fine.';
  } else if (!mobile.startsWith('09')) {
    errors.mobile =
      'A Philippine mobile number starts with 09.';
  } else if (mobile.length < 11) {
    errors.mobile =
      'That is only ' +
      mobile.length +
      ' digits. Enter all 11 (for example 0917 123 4567).';
  } else if (mobile.length > 11) {
    errors.mobile =
      'That is ' +
      mobile.length +
      ' digits. A mobile number has 11.';
  }

  return {
    ok: Object.keys(errors).length === 0,
    errors: errors,
    clean: {
      name: name,
      mobile: mobile,
      type: type
    }
  };
}

// Duplicate warnings. Customers are not automatically merged.
function tahianFindDuplicateCustomers(clean, customers) {
  const name = tahianNormalizeName(clean.name);
  const found = [];

  customers.forEach((customer) => {
    const sameName =
      name !== '' &&
      tahianNormalizeName(customer.name) === name;

    const sameMobile =
      clean.mobile !== '' &&
      tahianNormalizeMobile(customer.mobile) ===
        clean.mobile;

    if (sameName || sameMobile) {
      found.push({
        customer: customer,
        sameName: sameName,
        sameMobile: sameMobile
      });
    }
  });

  return found;
}

function tahianRegisterCustomer(details) {
  const check = tahianValidateCustomer(details);

  if (!check.ok) return null;

  // Lock in the IDs of older orders first, so a new customer with the
  // same name cannot make those orders ambiguous.
  tahianPersistOrderLinks();

  const stored = tahianReadCustomerStorage();

  const customer = tahianCleanCustomer({
    id: tahianNextCustomerId(stored.customers),
    name: check.clean.name,
    mobile: check.clean.mobile,
    type: check.clean.type,
    sizeBased: false,
    measurements: []
  });

  stored.customers.push(customer);

  return {
    customer: customer,
    saved: tahianSaveCustomers(stored.customers)
  };
}

// ================================================================
// CUSTOMER AND ORDER ASSOCIATIONS
// ================================================================

// Find the customer an order belongs to, or null when it cannot be decided safely.
// Match using customer ID first. An order that carries an ID is never matched by name.
// Legacy records without IDs require a unique matching name
// and a matching or missing mobile number.
function tahianFindCustomerForOrder(customers, order) {
  if (order.customerId) {
    return customers.find(
      (customer) => customer.id === order.customerId
    ) || null;
  }

  const sameName = customers.filter(
    (customer) =>
      tahianNormalizeName(customer.name) ===
      tahianNormalizeName(order.customer)
  );

  const phoneAgrees =
    !order.phone ||
    (
      sameName.length === 1 &&
      tahianNormalizeMobile(order.phone) ===
        sameName[0].mobile
    );

  return (sameName.length === 1 && phoneAgrees)
    ? sameName[0]
    : null;
}

function tahianLinkOrdersToCustomers(customers, orders) {
  const byCustomer = {};
  const unlinked = [];

  customers.forEach((customer) => {
    byCustomer[customer.id] = [];
  });

  orders.forEach((order) => {
    const match = tahianFindCustomerForOrder(customers, order);

    if (match) {
      byCustomer[match.id].push(order);
    } else {
      unlinked.push(order);
    }
  });

  return {
    byCustomer: byCustomer,
    unlinked: unlinked
  };
}

// Save the customer ID on older orders that were matched by name and mobile,
// so a later rename, or a new customer with the same name, cannot disconnect them.
// Only matches the rule above accepts are saved. Ambiguous orders stay untouched.
// Nothing is written when storage is damaged or there is nothing to change.
function tahianPersistOrderLinks() {
  const customerData = tahianReadCustomerStorage();
  const orderData = tahianReadOrderStorage();

  if (customerData.damaged || orderData.damaged) return false;

  let changed = false;

  orderData.orders.forEach((order) => {
    if (order.customerId) return;

    const match = tahianFindCustomerForOrder(
      customerData.customers,
      order
    );

    if (match) {
      order.customerId = match.id;
      changed = true;
    }
  });

  return changed ? tahianSaveOrders(orderData.orders) : false;
}

// Search used by the Customers list and the Create Order picker.
// Matches part of the name, the customer ID, or the mobile number
// ("0917 123 4567" and "+63 917 123 4567" both find 09171234567).
function tahianCustomerMatchesQuery(customer, query) {
  const text = String(query == null ? '' : query).trim();

  if (text === '') return true;

  const compact = text.toLowerCase().replace(/\s+/g, '');
  const idQuery = compact.replace(/-/g, '');

  if (
    tahianNormalizeName(customer.name).replace(/ /g, '')
      .includes(compact)
  ) return true;

  if (
    idQuery !== '' &&
    String(customer.id || '').toLowerCase().replace(/-/g, '')
      .includes(idQuery)
  ) return true;

  if (/^[\d\s+()-]+$/.test(text)) {
    let digits = text.replace(/\D/g, '');

    if (/^639/.test(digits)) digits = '0' + digits.slice(2);

    const mobile = String(customer.mobile || '').replace(/\D/g, '');

    return digits !== '' && mobile.includes(digits);
  }

  return false;
}

// Calculate measurement status using actual saved records.
function tahianCustomerMeasurementStatus(
  customer,
  linkedOrders
) {
  const onOrders = linkedOrders.some(
    (order) => order.measurements.length > 0
  );

  if (
    customer.measurements.length > 0 ||
    onOrders
  ) {
    return 'Recorded';
  }

  return customer.sizeBased
    ? 'Per size'
    : 'Not recorded';
}

function tahianCustomerProfileUrl(customer) {
  return (
    TAHIAN_ROUTES.customer_profile +
    '?id=' +
    encodeURIComponent(customer.id)
  );
}

// ================================================================
// CUSTOMER PROFILE: EDIT DETAILS AND MEASUREMENTS
// ================================================================

// A customer's type may change only while no saved measurements
// or linked orders could become inconsistent with it.
function tahianCanChangeCustomerType(customer, linkedOrders) {
  if (customer.measurements.length > 0) {
    return {
      allowed: false,
      reason:
        'Type is locked because this customer has saved measurements.'
    };
  }

  if (linkedOrders.length > 0) {
    return {
      allowed: false,
      reason:
        'Type is locked because this customer already has orders.'
    };
  }

  return { allowed: true, reason: '' };
}

// Edit name, mobile and type. The customer ID never changes.
// Order snapshots (name and mobile written on each order) are not edited.
function tahianUpdateCustomer(id, details) {
  const check = tahianValidateCustomer(details);

  if (!check.ok) {
    return { ok: false, errors: check.errors };
  }

  const stored = tahianReadCustomerStorage();

  const index = stored.customers.findIndex(
    (customer) => customer.id === id
  );

  if (index === -1) {
    return {
      ok: false,
      errors: { form: 'This customer could not be found.' }
    };
  }

  const current = stored.customers[index];

  const linked =
    tahianLinkOrdersToCustomers(
      stored.customers,
      tahianGetOrders()
    ).byCustomer[current.id] || [];

  if (
    check.clean.type !== current.type &&
    !tahianCanChangeCustomerType(current, linked).allowed
  ) {
    return {
      ok: false,
      errors: {
        type:
          'The customer type cannot be changed after measurements or orders exist.'
      }
    };
  }

  // Older orders are linked by name and mobile. Add the customer ID to
  // them first so a new name or mobile does not unlink them.
  const identityChanged =
    check.clean.name !== current.name ||
    check.clean.mobile !== current.mobile;

  if (identityChanged) {
    const unlinkedById = linked.filter(
      (order) => !order.customerId
    );

    for (const order of unlinkedById) {
      const result = tahianUpdateOrder(order.id, {
        customerId: current.id
      });

      if (!result || !result.saved) {
        return {
          ok: false,
          errors: {
            form:
              'The changes could not be saved because browser storage is full or blocked.'
          }
        };
      }
    }
  }

  const updated = tahianCleanCustomer({
    ...current,
    name: check.clean.name,
    mobile: check.clean.mobile,
    type: check.clean.type
  });

  stored.customers[index] = updated;

  return {
    ok: true,
    customer: updated,
    saved: tahianSaveCustomers(stored.customers)
  };
}

function tahianTwoDecimals(text) {
  return /^\d+(\.\d{1,2})?$/.test(text);
}

// Validate one measurement form.
// details: { garment, category, values: { Chest: '38', ... } }
function tahianValidateMeasurement(details) {
  const input = details || {};

  const garment = String(
    input.garment == null ? '' : input.garment
  )
    .trim()
    .replace(/\s+/g, ' ');

  const set = TAHIAN_MEASURE_SETS[input.category];
  const errors = {};
  const values = [];

  if (garment === '' || !set) {
    errors.garment = 'Choose the garment.';
  } else if (garment.length > 60) {
    errors.garment = 'Use 60 characters or fewer.';
  }

  if (set) {
    set.labels.forEach((label) => {
      const source = input.values || {};

      const raw = String(
        source[label] == null ? '' : source[label]
      ).trim();

      if (raw === '') {
        errors[label] =
          'Enter ' + label.toLowerCase() + ' in inches.';
      } else if (!/^\d+(\.\d+)?$/.test(raw)) {
        errors[label] = 'Enter a number such as 17 or 17.5.';
      } else if (Number(raw) <= 0) {
        errors[label] = 'Must be more than 0.';
      } else if (Number(raw) > 100) {
        errors[label] = 'Must be 100 inches or less.';
      } else if (!tahianTwoDecimals(raw)) {
        errors[label] = 'Use at most 2 decimal places.';
      } else {
        values.push([label, Number(raw)]);
      }
    });
  }

  return {
    ok: Object.keys(errors).length === 0,
    errors: errors,
    clean: {
      garment: garment,
      category: input.category,
      values: values
    }
  };
}

function tahianNextMeasurementId(customer) {
  const highest = customer.measurements.reduce(
    (max, record) =>
      Math.max(max, parseInt(record.id.slice(2), 10) || 0),
    0
  );

  return 'M-' + String(highest + 1).padStart(4, '0');
}

// Add a NEW measurement record. Earlier records are never changed.
// Bulk customers are measured per size, so they are refused here.
function tahianAddCustomerMeasurement(customerId, details) {
  const check = tahianValidateMeasurement(details);

  if (!check.ok) {
    return { ok: false, errors: check.errors };
  }

  const stored = tahianReadCustomerStorage();

  const customer = stored.customers.find(
    (item) => item.id === customerId
  );

  if (!customer) {
    return {
      ok: false,
      errors: { form: 'This customer could not be found.' }
    };
  }

  if (customer.type === 'Bulk') {
    return {
      ok: false,
      errors: {
        form: 'Bulk customers are measured per size, not individually.'
      }
    };
  }

  const record = tahianCleanMeasurementRecord({
    id: tahianNextMeasurementId(customer),
    garment: check.clean.garment,
    category: check.clean.category,
    date: TAHIAN_DEMO_TODAY,
    source: 'profile',
    values: check.clean.values
  });

  customer.measurements.push(record);

  return {
    ok: true,
    record: record,
    saved: tahianSaveCustomers(stored.customers)
  };
}

// Guess upper or lower body from the measurement names.
function tahianMeasurementCategoryOf(labels) {
  return labels.some((label) =>
    ['Waist', 'Hip', 'Inseam'].includes(label)
  )
    ? 'lower'
    : 'upper';
}

function tahianMeasurementSignature(record) {
  return [
    tahianNormalizeName(record.garment),
    record.date || '',
    JSON.stringify(record.values)
  ].join('|');
}

// All measurement records for one customer, newest first:
// 1. records saved from the profile (customer.measurements)
// 2. measurements on linked orders (read only, never copied)
// An order is skipped when a saved record already covers it.
// Each record also gets:
//   isLatest      newest record for its garment
//   hasPrevious   an older record exists for the same garment
//   changes       null when no reliable comparison exists,
//                 otherwise [{ label, from, to }]
function tahianCustomerMeasurementRecords(customer, linkedOrders) {
  const records = [];
  const seenOrders = new Set();
  const seenSignatures = new Set();

  customer.measurements.forEach((item) => {
    const record = {
      key: 'profile:' + item.id,
      id: item.id,
      source: 'profile',
      orderId: item.orderId || '',
      garment: item.garment,
      garmentKey: tahianNormalizeName(item.garment),
      category: item.category,
      date: item.date,
      values: item.values,
      rank: parseInt(item.id.slice(2), 10) || 0
    };

    records.push(record);
    seenSignatures.add(tahianMeasurementSignature(record));

    if (record.orderId) {
      seenOrders.add(tahianNormOrderId(record.orderId));
    }
  });

  linkedOrders.forEach((order) => {
    const values = order.measurements.filter(
      (entry) => entry[1] > 0
    );

    if (
      values.length === 0 ||
      seenOrders.has(tahianNormOrderId(order.id))
    ) return;

    const match = /(\d+)\s*$/.exec(order.id);

    const record = {
      key: 'order:' + order.id,
      id: order.id,
      source: 'order',
      orderId: order.id,
      garment: order.garment,
      garmentKey: tahianNormalizeName(order.garment),
      category: tahianMeasurementCategoryOf(
        values.map((entry) => entry[0])
      ),
      date: order.orderDate,
      values: values,
      rank: match ? parseInt(match[1], 10) : 0
    };

    if (seenSignatures.has(tahianMeasurementSignature(record))) {
      return;
    }

    records.push(record);
  });

  // Newest date first. Unknown dates go last.
  // On the same date, a profile update comes before an order.
  records.sort((a, b) => {
    if (a.date !== b.date) {
      if (!a.date) return 1;
      if (!b.date) return -1;

      return a.date < b.date ? 1 : -1;
    }

    if (a.source !== b.source) {
      return a.source === 'profile' ? -1 : 1;
    }

    return b.rank - a.rank;
  });

  // An order that reused the previous record of the same garment
  // (same values, both dated) adds nothing new, so it is not listed again.
  // The order itself still keeps its own measurements.
  const lastByGarment = {};
  const repeated = new Set();

  for (let i = records.length - 1; i >= 0; i--) {
    const record = records[i];

    const signature = JSON.stringify(
      record.values
        .map((entry) => [entry[0], entry[1]])
        .sort((a, b) => (a[0] < b[0] ? -1 : 1))
    );

    const previous = lastByGarment[record.garmentKey];

    if (
      record.source === 'order' &&
      record.date &&
      previous &&
      previous.date &&
      previous.signature === signature
    ) {
      repeated.add(record);
      continue;
    }

    lastByGarment[record.garmentKey] = {
      signature: signature,
      date: record.date
    };
  }

  if (repeated.size > 0) {
    for (let i = records.length - 1; i >= 0; i--) {
      if (repeated.has(records[i])) records.splice(i, 1);
    }
  }

  const seenGarments = new Set();

  records.forEach((record, index) => {
    record.isLatest = !seenGarments.has(record.garmentKey);
    seenGarments.add(record.garmentKey);

    const previous =
      records
        .slice(index + 1)
        .find((item) => item.garmentKey === record.garmentKey) ||
      null;

    record.hasPrevious = Boolean(previous);
    record.changes = null;

    // Compare only when both records have a known date.
    if (previous && record.date && previous.date) {
      record.changes = [];

      record.values.forEach((entry) => {
        const old = previous.values.find(
          (item) => item[0] === entry[0]
        );

        if (old && old[1] !== entry[1]) {
          record.changes.push({
            label: entry[0],
            from: old[1],
            to: entry[1]
          });
        }
      });
    }
  });

  return records;
}

// ================================================================
// REUSABLE ADD CUSTOMER MODAL
// ================================================================
//
// One registration dialog for every page.
//   1. Put <tahian-customer-modal></tahian-customer-modal> inside <main>.
//   2. Open it from any button: @click="tahianOpenAddCustomer()"
//      (optional text to prefill: tahianOpenAddCustomer(searchText)).
//   3. After a customer is saved, the modal shows its own success message
//      and sends a "tahian-customer-added" event with { customer }.
//      A page that needs to react (Customers, Create Order) listens with
//      @tahian-customer-added.window="..."
// All saving and checking is done by the customer helpers above.

function tahianOpenAddCustomer(prefill) {
  window.dispatchEvent(
    new CustomEvent('tahian-add-customer', {
      detail: { prefill: prefill || '' }
    })
  );
}

function tahianCustomerModalHTML() {
  return `
    <div x-data="tahianCustomerModal()"
         @tahian-add-customer.window="show($event.detail)"
         @keydown.escape.window="isOpen && closeModal()"
         x-effect="isOpen; dups; submitted; saveError; form.type; toastMessage; $nextTick(() => window.lucide && lucide.createIcons())">

      <div class="fixed inset-0 z-50 flex items-end justify-center bg-ink/50 p-0 backdrop-blur-sm sm:items-center sm:p-4"
           x-cloak x-show="isOpen" @click.self="!dirty && closeModal()">
        <div class="max-h-full w-full max-w-md overflow-y-auto rounded-t-2xl border border-line bg-surface p-5 shadow-xl sm:rounded-2xl sm:p-6"
             role="dialog" aria-modal="true" aria-labelledby="add-customer-title" x-ref="dialog" @keydown.tab="trapFocus($event)">
          <form @submit.prevent="submit()" novalidate autocomplete="off" class="space-y-4">

            <div class="flex items-center justify-between gap-3 border-b border-line pb-3">
              <div class="min-w-0">
                <h2 id="add-customer-title" class="font-sans text-lg font-semibold leading-6 text-brand-deep">Add New Customer</h2>
                <p class="mt-0.5 text-sm text-muted">Register a customer for future orders.</p>
              </div>
              <button type="button" @click="closeModal()" class="shrink-0 text-muted hover:text-ink" aria-label="Close"><i class="h-5 w-5" data-lucide="x"></i></button>
            </div>

            <div>
              <span class="mb-1.5 block text-sm font-semibold text-brand-deep" id="cust-type-label">Customer type <span class="text-wine">*</span></span>
              <div class="grid grid-cols-2 gap-1 rounded-lg bg-blush p-1" role="radiogroup" aria-labelledby="cust-type-label">
                <button type="button" role="radio" @click="setType('Individual')" :aria-checked="form.type === 'Individual'"
                        :class="form.type === 'Individual' ? 'bg-surface text-brand-deep shadow-sm ring-1 ring-line' : 'text-muted hover:text-ink'"
                        class="flex h-10 items-center justify-center gap-2 rounded-md text-sm font-medium transition focus-visible:ring-2 focus-visible:ring-brand/40">
                  <i class="h-4 w-4" data-lucide="user-round"></i> Individual
                </button>
                <button type="button" role="radio" @click="setType('Bulk')" :aria-checked="form.type === 'Bulk'"
                        :class="form.type === 'Bulk' ? 'bg-surface text-brand-deep shadow-sm ring-1 ring-line' : 'text-muted hover:text-ink'"
                        class="flex h-10 items-center justify-center gap-2 rounded-md text-sm font-medium transition focus-visible:ring-2 focus-visible:ring-brand/40">
                  <i class="h-4 w-4" data-lucide="building-2"></i> Bulk
                </button>
              </div>
            </div>

            <div>
              <label for="cust-name" class="mb-1.5 block text-sm font-semibold text-brand-deep"><span x-text="form.type === 'Bulk' ? 'Organization name' : 'Full name'"></span> <span class="text-wine">*</span></label>
              <input id="cust-name" type="text" x-ref="nameInput" x-model="form.name" @input="onEdit()" maxlength="80"
                     :placeholder="form.type === 'Bulk' ? 'e.g. MSU IIT' : 'e.g. Juan dela Cruz'"
                     :aria-invalid="fieldError('name') ? 'true' : 'false'" aria-describedby="cust-name-error"
                     :class="fieldError('name') ? 'border-wine focus:border-wine focus:ring-wine/20' : 'border-line focus:border-brand focus:ring-brand/30'"
                     class="h-11 w-full rounded-lg border bg-surface px-3.5 text-base focus:outline-none focus:ring-2 sm:text-[15px]"/>
              <p id="cust-name-error" class="mt-1.5 text-sm font-medium text-wine" role="alert" x-show="fieldError('name')" x-text="fieldError('name')"></p>
            </div>

            <div>
              <label for="cust-mobile" class="mb-1.5 block text-sm font-semibold text-brand-deep">Mobile number <span class="text-wine">*</span></label>
              <input id="cust-mobile" type="tel" inputmode="tel" x-ref="mobileInput" x-model="form.mobile" @input="onEdit()" maxlength="20" placeholder="09XX XXX XXXX"
                     :aria-invalid="fieldError('mobile') ? 'true' : 'false'" aria-describedby="cust-mobile-help cust-mobile-error"
                     :class="fieldError('mobile') ? 'border-wine focus:border-wine focus:ring-wine/20' : 'border-line focus:border-brand focus:ring-brand/30'"
                     class="h-11 w-full rounded-lg border bg-surface px-3.5 text-base tabular-nums focus:outline-none focus:ring-2 sm:text-[15px]"/>
              <p id="cust-mobile-error" class="mt-1.5 text-sm font-medium text-wine" role="alert" x-show="fieldError('mobile')" x-text="fieldError('mobile')"></p>
              <p id="cust-mobile-help" class="mt-1.5 text-sm text-muted" x-show="!fieldError('mobile')">11 digits starting with 09. Spaces and dashes are fine.</p>
            </div>

            <div class="rounded-lg border border-ochre/30 bg-sand px-3 py-2.5 text-sm text-ochre" role="alert" x-show="dups.length > 0">
              <p class="flex items-center gap-1.5 font-semibold"><i class="h-4 w-4" data-lucide="alert-triangle"></i> Possible duplicate customer</p>
              <ul class="mt-1.5 space-y-1">
                <template x-for="d in dups" :key="d.customer.id">
                  <li>
                    <span class="font-semibold" x-text="d.customer.name"></span>
                    <span class="tabular-nums" x-text="'(' + d.customer.id + ' · ' + formatMobile(d.customer.mobile) + ')'"></span>
                    <span x-text="'— ' + dupReason(d)"></span>
                  </li>
                </template>
              </ul>
              <p class="mt-2">If this is the same customer, cancel and use the existing record.</p>
              <label class="mt-2 flex cursor-pointer items-start gap-2 font-medium">
                <input type="checkbox" x-ref="duplicateConfirm" x-model="duplicateConfirmed" class="mt-0.5 h-4 w-4 shrink-0 accent-brand"/>
                <span>I confirm this is a different customer.</span>
              </label>
            </div>

            <p class="rounded-lg bg-rosebg px-3 py-2 text-sm font-medium text-wine" role="alert" x-show="saveError" x-text="saveError"></p>

            <div class="flex items-center justify-end gap-2 pt-1">
              <button type="button" @click="closeModal()" class="h-10 rounded-lg border border-line px-4 text-sm font-medium text-brand transition hover:bg-blush focus-visible:ring-2 focus-visible:ring-brand/40">Cancel</button>
              <button type="submit" :disabled="saving || (dupSeen && !duplicateConfirmed)"
                      class="h-10 rounded-lg bg-brand px-4 text-sm font-semibold text-onbrand transition hover:bg-brand-deep focus-visible:ring-2 focus-visible:ring-brand/40 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:bg-brand"
                      x-text="saving ? 'Saving…' : (dupSeen ? 'Save Anyway' : 'Save Customer')"></button>
            </div>
          </form>
        </div>
      </div>

      <div aria-live="polite" role="status" x-cloak x-show="toastMessage !== ''" x-transition
           class="fixed bottom-4 left-4 right-4 z-[70] flex items-center gap-3 rounded-xl bg-brand-deep px-4 py-3 text-sm text-onbrand shadow-xl sm:left-auto sm:right-6 sm:bottom-6 sm:max-w-md">
        <i class="h-[18px] w-[18px] shrink-0 text-sage" data-lucide="check-circle-2"></i> <span x-text="toastMessage"></span>
      </div>
    </div>`;
}

if (
  window.customElements &&
  !customElements.get('tahian-customer-modal')
) {
  customElements.define(
    'tahian-customer-modal',
    class extends HTMLElement {
      connectedCallback() {
        if (this.hasAttribute('data-ready')) return;

        this.setAttribute('data-ready', '');
        this.style.display = 'contents';
        this.innerHTML = tahianCustomerModalHTML();
      }
    }
  );
}

// Alpine state for the modal above.
function tahianCustomerModal() {
  return {
    isOpen: false,
    form: { type: 'Individual', name: '', mobile: '' },
    submitted: false,
    dups: [],
    dupSeen: false,
    duplicateConfirmed: false,
    previousFocus: null,
    saving: false,
    saveError: '',
    toastMessage: '',
    toastTimer: null,

    // prefill (optional): text typed in a search box. Digits become the
    // mobile number; other text becomes the name.
    show(detail) {
      const text = String(
        detail && detail.prefill ? detail.prefill : ''
      ).trim();

      this.previousFocus = document.activeElement;
      this.form = { type: 'Individual', name: '', mobile: '' };

      if (text !== '') {
        if (/^[\d\s+()-]+$/.test(text)) {
          this.form.mobile = text.slice(0, 20);
        } else if (!/^c-?\d+$/i.test(text)) {
          this.form.name = text.slice(0, 80);
        }
      }

      this.submitted = false;
      this.dups = [];
      this.dupSeen = false;
      this.duplicateConfirmed = false;
      this.saving = false;
      this.saveError = '';
      this.isOpen = true;

      this.$nextTick(() => {
        const input =
          this.form.name === ''
            ? this.$refs.nameInput
            : this.$refs.mobileInput;

        if (input) input.focus();
      });
    },

    get dirty() {
      return (
        this.form.name.trim() !== '' ||
        this.form.mobile.trim() !== ''
      );
    },

    closeModal() {
      if (this.saving) return;

      this.isOpen = false;
      this.restoreFocus();
    },

    restoreFocus() {
      this.$nextTick(() => {
        const target = this.previousFocus;

        if (target && target.isConnected) target.focus();
      });
    },

    // Keep keyboard navigation inside the open dialog.
    trapFocus(event) {
      const dialog = this.$refs.dialog;

      if (!dialog) return;

      const controls = Array.from(
        dialog.querySelectorAll(
          'button, input, select, textarea, a[href]'
        )
      ).filter(
        (el) =>
          !el.disabled &&
          el.tabIndex >= 0 &&
          el.getClientRects().length > 0
      );

      if (!controls.length) return;

      const first = controls[0];
      const last = controls[controls.length - 1];

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (
        !event.shiftKey &&
        document.activeElement === last
      ) {
        event.preventDefault();
        first.focus();
      }
    },

    setType(value) {
      this.form.type = value;
      this.onEdit();
    },

    // Any change means an earlier duplicate warning no longer applies.
    onEdit() {
      this.dups = [];
      this.dupSeen = false;
      this.duplicateConfirmed = false;
      this.saveError = '';
    },

    get check() {
      return tahianValidateCustomer(this.form);
    },

    fieldError(key) {
      return this.submitted ? (this.check.errors[key] || '') : '';
    },

    formatMobile(mobile) {
      return tahianFormatMobile(mobile) || 'No mobile';
    },

    dupReason(match) {
      if (match.sameName && match.sameMobile) {
        return 'same name and mobile number';
      }

      return match.sameName ? 'same name' : 'same mobile number';
    },

    submit() {
      // Blocks double clicks and repeat Enter presses.
      if (this.saving || !this.isOpen) return;

      this.submitted = true;
      this.saveError = '';

      const check = tahianValidateCustomer(this.form);

      if (!check.ok) {
        const target = check.errors.name
          ? this.$refs.nameInput
          : this.$refs.mobileInput;

        this.$nextTick(() => target && target.focus());
        return; // Everything typed is kept.
      }

      // Require deliberate confirmation, not a second accidental Enter press.
      const dups = tahianFindDuplicateCustomers(
        check.clean,
        tahianGetCustomers()
      );

      const sameMatches =
        dups.length === this.dups.length &&
        dups.every((d) =>
          this.dups.some(
            (old) =>
              old.customer.id === d.customer.id &&
              old.sameName === d.sameName &&
              old.sameMobile === d.sameMobile
          )
        );

      if (
        dups.length > 0 &&
        (!this.duplicateConfirmed || !sameMatches)
      ) {
        this.dups = dups;
        this.dupSeen = true;
        this.duplicateConfirmed = false;

        this.$nextTick(
          () =>
            this.$refs.duplicateConfirm &&
            this.$refs.duplicateConfirm.focus()
        );

        return;
      }

      this.saving = true;

      const result = tahianRegisterCustomer(this.form);

      // Success is only reported when the record was really saved.
      if (!result || !result.saved) {
        this.saving = false;

        this.saveError = result
          ? 'The customer could not be saved because browser storage is full or blocked. Nothing was added.'
          : 'The customer details could not be saved. Nothing was added.';

        return;
      }

      this.isOpen = false;
      this.saving = false;
      this.restoreFocus();

      this.showToast(
        result.customer.name + ' was added as ' + result.customer.id + '.'
      );

      window.dispatchEvent(
        new CustomEvent('tahian-customer-added', {
          detail: { customer: result.customer }
        })
      );
    },

    showToast(message) {
      this.toastMessage = message;

      clearTimeout(this.toastTimer);

      this.toastTimer = setTimeout(() => {
        this.toastMessage = '';
      }, 5000);
    }
  };
}

// ================================================================
// SHARED INVENTORY RECORDS
// ================================================================
//
// One inventory list for the whole app (Inventory page now; Dashboard
// and Reports later). Saved in localStorage under TAHIAN_INVENTORY_KEY.
// Orders do NOT deduct materials yet: usage is recorded by hand with
// Adjust Stock.

const TAHIAN_INVENTORY_KEY = 'tahian_demo_inventory';
const TAHIAN_INVENTORY_BACKUP_KEY = 'tahian_demo_inventory_backup';
const TAHIAN_INVENTORY_MAX_QTY = 100000;

// "value" is what is saved; "label" is the filter tab; "name" is the
// text shown in the Category column; "unit" is the suggested unit.
const TAHIAN_INVENTORY_CATEGORIES = [
  { value: 'Fabric', label: 'Fabrics', name: 'Fabric', unit: 'm' },
  { value: 'Thread', label: 'Threads', name: 'Thread', unit: 'spools' },
  { value: 'Hardware', label: 'Hardware / Notions', name: 'Hardware / Notions', unit: 'pcs' }
];

// decimals: true  -> quantities such as 12.5 are allowed (meters)
// decimals: false -> whole numbers only (countable things)
const TAHIAN_INVENTORY_UNITS = {
  m: { label: 'Meters', short: 'm', one: 'm', decimals: true },
  pcs: { label: 'Pieces', short: 'pcs', one: 'pc', decimals: false },
  spools: { label: 'Spools', short: 'spools', one: 'spool', decimals: false }
};

const TAHIAN_ADJUST_REASONS = [
  'Material Used',
  'Damaged',
  'Stock Count Correction',
  'Other'
];

const TAHIAN_STOCK_STATUS_LABELS = {
  in: 'In Stock',
  low: 'Low Stock',
  out: 'Out of Stock'
};

// Original sample materials. updatedAt stays null because we do not
// know when these were last changed.
const TAHIAN_INVENTORY_SEED = [
  {
    id: 'INV-001',
    name: 'Silk Charmeuse',
    spec: 'Royal Blue',
    location: 'Rack A-3',
    category: 'Fabric',
    unit: 'm',
    qty: 15,
    min: 10,
    updatedAt: null,
    lastAction: ''
  },
  {
    id: 'INV-002',
    name: 'Shirt Buttons',
    spec: 'Perlmutt White (12mm)',
    location: 'Bin B-12',
    category: 'Hardware',
    unit: 'pcs',
    qty: 15,
    min: 50,
    updatedAt: null,
    lastAction: ''
  },
  {
    id: 'INV-003',
    name: 'Heavy Thread',
    spec: 'Black Polyester',
    location: 'Spool Rack 1',
    category: 'Thread',
    unit: 'spools',
    qty: 2,
    min: 5,
    updatedAt: null,
    lastAction: ''
  }
];

function tahianIsInventoryCategory(value) {
  return TAHIAN_INVENTORY_CATEGORIES.some(
    (category) => category.value === value
  );
}

function tahianIsInventoryUnit(value) {
  return (
    typeof value === 'string' &&
    Object.prototype.hasOwnProperty.call(TAHIAN_INVENTORY_UNITS, value)
  );
}

function tahianRoundQty(value) {
  return Math.round(value * 100) / 100;
}

// Reads one quantity typed by the user ("15", "12.5").
// Whole-number units (pieces, spools) refuse decimals.
// Returns { ok: true, value } or { ok: false, error }.
function tahianParseQuantity(text, unitKey) {
  const raw = String(text == null ? '' : text).trim();
  const unit = tahianIsInventoryUnit(unitKey)
    ? TAHIAN_INVENTORY_UNITS[unitKey]
    : null;

  if (raw === '') {
    return { ok: false, error: 'Enter a quantity. Use 0 if there is none.' };
  }

  if (raw.startsWith('-')) {
    return { ok: false, error: 'Quantity cannot be negative.' };
  }

  if (!/^\d+(\.\d+)?$/.test(raw)) {
    return { ok: false, error: 'Enter a number such as 15 or 12.5.' };
  }

  if (unit && !unit.decimals && raw.includes('.')) {
    return {
      ok: false,
      error: 'Use a whole number. ' + unit.label + ' cannot be fractional.'
    };
  }

  if (!/^\d+(\.\d{1,2})?$/.test(raw)) {
    return { ok: false, error: 'Use at most 2 decimal places.' };
  }

  const value = Number(raw);

  if (!isFinite(value) || value > TAHIAN_INVENTORY_MAX_QTY) {
    return { ok: false, error: 'Must be 100,000 or less.' };
  }

  return { ok: true, value: value };
}

// Stock status. Used everywhere so the labels always agree.
//   out: nothing left
//   low: some left, but at or below the minimum
//   in:  above the minimum
function tahianInventoryStatus(item) {
  if (item.qty <= 0) return 'out';

  return item.qty <= item.min ? 'low' : 'in';
}

// "15 m", "1 spool", "2 spools", "12.5 m"
function tahianFormatInventoryQty(item, value) {
  const qty = value === undefined ? item.qty : value;
  const unit = TAHIAN_INVENTORY_UNITS[item.unit];

  return (
    Number(qty).toLocaleString('en-US', { maximumFractionDigits: 2 }) +
    ' ' +
    (qty === 1 ? unit.one : unit.short)
  );
}

// { date: 'Nov 24, 2026', time: '12:40 PM' }, or null when unknown.
function tahianFormatInventoryTime(iso) {
  const when = new Date(iso);

  if (!iso || isNaN(when.getTime())) return null;

  return {
    date: when.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric'
    }),
    time: when.toLocaleTimeString('en-US', {
      hour: 'numeric',
      minute: '2-digit'
    })
  };
}

function tahianCleanInventoryItem(item) {
  if (!item || typeof item !== 'object') return null;

  if (
    typeof item.id !== 'string' ||
    !/^INV-\d{3,}$/.test(item.id.trim())
  ) return null;

  if (
    typeof item.name !== 'string' ||
    item.name.trim() === ''
  ) return null;

  if (!tahianIsInventoryCategory(item.category)) return null;

  if (!tahianIsInventoryUnit(item.unit)) return null;

  const validQty = (value) =>
    typeof value === 'number' &&
    isFinite(value) &&
    value >= 0 &&
    value <= TAHIAN_INVENTORY_MAX_QTY &&
    (TAHIAN_INVENTORY_UNITS[item.unit].decimals || Number.isInteger(value));

  if (!validQty(item.qty) || !validQty(item.min)) return null;

  return {
    id: item.id.trim(),
    name: item.name.trim(),
    spec: typeof item.spec === 'string' ? item.spec.trim() : '',
    location: typeof item.location === 'string' ? item.location.trim() : '',
    category: item.category,
    unit: item.unit,
    qty: item.qty,
    min: item.min,

    updatedAt:
      typeof item.updatedAt === 'string' &&
      !isNaN(new Date(item.updatedAt).getTime())
        ? item.updatedAt
        : null,

    lastAction:
      typeof item.lastAction === 'string'
        ? item.lastAction.trim()
        : ''
  };
}

function tahianBackupBadInventory(raw) {
  try {
    if (localStorage.getItem(TAHIAN_INVENTORY_BACKUP_KEY) === null) {
      localStorage.setItem(TAHIAN_INVENTORY_BACKUP_KEY, raw);
    }
  } catch (_) {
    // Browser storage may be unavailable.
  }
}

function tahianSaveInventory(items) {
  try {
    localStorage.setItem(TAHIAN_INVENTORY_KEY, JSON.stringify(items));

    return true;
  } catch (_) {
    return false;
  }
}

// Same approach as the order and customer storage: first visit saves the
// sample materials; unreadable data is backed up once, never overwritten
// by the backup.
function tahianReadInventoryStorage() {
  const defaults = JSON.parse(JSON.stringify(TAHIAN_INVENTORY_SEED));

  let raw;

  try {
    raw = localStorage.getItem(TAHIAN_INVENTORY_KEY);
  } catch (_) {
    return { items: defaults, damaged: true };
  }

  if (raw === null) {
    tahianSaveInventory(defaults);

    return { items: defaults, damaged: false };
  }

  let parsed;

  try {
    parsed = JSON.parse(raw);
  } catch (_) {
    tahianBackupBadInventory(raw);

    return { items: defaults, damaged: true };
  }

  if (!Array.isArray(parsed)) {
    tahianBackupBadInventory(raw);

    return { items: defaults, damaged: true };
  }

  const seenIds = new Set();
  const items = [];

  parsed.forEach((entry) => {
    const clean = tahianCleanInventoryItem(entry);

    if (!clean || seenIds.has(clean.id)) return;

    seenIds.add(clean.id);
    items.push(clean);
  });

  const damaged = items.length !== parsed.length;

  if (damaged) {
    tahianBackupBadInventory(raw);
  }

  if (items.length === 0) {
    return { items: defaults, damaged: true };
  }

  return { items: items, damaged: damaged };
}

function tahianGetInventory() {
  return tahianReadInventoryStorage().items;
}

function tahianGetInventoryItem(id) {
  const key = String(id == null ? '' : id).trim().toUpperCase();

  if (key === '') return null;

  return tahianGetInventory().find(
    (item) => item.id.toUpperCase() === key
  ) || null;
}

// Materials that need replenishing: Low Stock and Out of Stock.
// Dashboard and Reports can use this later.
function tahianGetLowStockItems() {
  return tahianGetInventory().filter(
    (item) => tahianInventoryStatus(item) !== 'in'
  );
}

function tahianNextInventoryId(items) {
  const highest = items.reduce((max, item) => {
    const match = /^INV-(\d+)$/.exec(item.id);

    return Math.max(max, match ? parseInt(match[1], 10) : 0);
  }, 0);

  return 'INV-' + String(highest + 1).padStart(3, '0');
}

// Check the Add Material form. Quantities arrive as typed text.
function tahianValidateMaterial(details) {
  const input = details || {};

  const tidy = (value) =>
    String(value == null ? '' : value).trim().replace(/\s+/g, ' ');

  const name = tidy(input.name);
  const spec = tidy(input.spec);
  const location = tidy(input.location);
  const errors = {};

  if (name === '') {
    errors.name = 'Enter the material name.';
  } else if (name.length > 80) {
    errors.name = 'Use 80 characters or fewer.';
  }

  if (!tahianIsInventoryCategory(input.category)) {
    errors.category = 'Choose a category.';
  }

  if (!tahianIsInventoryUnit(input.unit)) {
    errors.unit = 'Choose a unit.';
  }

  if (spec.length > 80) {
    errors.spec = 'Use 80 characters or fewer.';
  }

  if (location.length > 40) {
    errors.location = 'Use 40 characters or fewer.';
  }

  const qty = tahianParseQuantity(input.qty, input.unit);
  const min = tahianParseQuantity(input.min, input.unit);

  if (!qty.ok) errors.qty = qty.error;
  if (!min.ok) errors.min = min.error;

  return {
    ok: Object.keys(errors).length === 0,
    errors: errors,
    clean: {
      name: name,
      category: input.category,
      unit: input.unit,
      qty: qty.ok ? qty.value : null,
      min: min.ok ? min.value : null,
      spec: spec,
      location: location
    }
  };
}

// A possible duplicate has the same name, specification and category.
// A different specification (for example another color) is a different
// material, so it is not flagged and nothing is merged.
function tahianFindDuplicateMaterials(clean, items) {
  const name = tahianNormalizeName(clean.name);
  const spec = tahianNormalizeName(clean.spec);

  return items.filter(
    (item) =>
      item.category === clean.category &&
      tahianNormalizeName(item.name) === name &&
      tahianNormalizeName(item.spec) === spec
  );
}

// Save one changed item back into the list.
function tahianCommitInventoryItem(stored, index, changes) {
  const updated = tahianCleanInventoryItem({
    ...stored.items[index],
    ...changes,
    updatedAt: new Date().toISOString()
  });

  if (!updated) {
    return { ok: false, errors: { form: 'The change could not be applied.' } };
  }

  stored.items[index] = updated;

  return {
    ok: true,
    item: updated,
    saved: tahianSaveInventory(stored.items)
  };
}

function tahianAddInventoryItem(details) {
  const check = tahianValidateMaterial(details);

  if (!check.ok) return { ok: false, errors: check.errors };

  const stored = tahianReadInventoryStorage();

  const item = tahianCleanInventoryItem({
    ...check.clean,
    id: tahianNextInventoryId(stored.items),
    updatedAt: new Date().toISOString(),
    lastAction: 'Added'
  });

  if (!item) {
    return { ok: false, errors: { form: 'The material could not be created.' } };
  }

  stored.items.push(item);

  return {
    ok: true,
    item: item,
    saved: tahianSaveInventory(stored.items)
  };
}

// Restock ADDS a received quantity to the current stock.
function tahianRestockInventoryItem(id, amountText) {
  const stored = tahianReadInventoryStorage();
  const index = stored.items.findIndex((item) => item.id === id);

  if (index === -1) {
    return { ok: false, errors: { form: 'This material could not be found.' } };
  }

  const current = stored.items[index];
  const amount = tahianParseQuantity(amountText, current.unit);

  if (!amount.ok) return { ok: false, errors: { amount: amount.error } };

  if (amount.value <= 0) {
    return { ok: false, errors: { amount: 'Enter more than 0.' } };
  }

  const next = tahianRoundQty(current.qty + amount.value);

  if (next > TAHIAN_INVENTORY_MAX_QTY) {
    return { ok: false, errors: { amount: 'Stock cannot go above 100,000.' } };
  }

  return tahianCommitInventoryItem(stored, index, {
    qty: next,
    lastAction: 'Restocked'
  });
}

// Adjust Stock records the corrected ACTUAL quantity on hand (use it for
// material used, damage or a stock count). It never adds to the old value.
function tahianAdjustInventoryItem(id, newQtyText, reason) {
  const stored = tahianReadInventoryStorage();
  const index = stored.items.findIndex((item) => item.id === id);

  if (index === -1) {
    return { ok: false, errors: { form: 'This material could not be found.' } };
  }

  const current = stored.items[index];
  const next = tahianParseQuantity(newQtyText, current.unit);
  const errors = {};

  if (!next.ok) {
    errors.qty = next.error;
  } else if (next.value === current.qty) {
    errors.qty = 'This matches the recorded stock. Enter a different quantity.';
  }

  if (!TAHIAN_ADJUST_REASONS.includes(reason)) {
    errors.reason = 'Choose a reason.';
  }

  if (Object.keys(errors).length > 0) return { ok: false, errors: errors };

  return tahianCommitInventoryItem(stored, index, {
    qty: next.value,
    lastAction: 'Adjusted · ' + reason
  });
}

// ================================================================
// SESSION MANAGEMENT
// ================================================================

function tahianReadDemoUser() {
  try {
    if (
      sessionStorage.getItem(
        TAHIAN_DEMO_SESSION
      ) !== 'yes'
    ) return null;

    const user = JSON.parse(
      sessionStorage.getItem(
        TAHIAN_DEMO_USER
      ) || 'null'
    );

    if (
      user &&
      (
        user.role === 'Owner' ||
        user.role === 'Staff'
      ) &&
      (
        user.username === 'admin' ||
        user.username === 'staff'
      ) &&
      TAHIAN_DEMO_ACCOUNTS[user.username].role ===
        user.role
    ) {
      return {
        username: user.username,
        role: user.role,
        name: user.name || user.role
      };
    }
  } catch (_) {
    // Invalid or expired demo session.
  }

  return null;
}

// ================================================================
// SHARED ALPINE APPLICATION STATE
// ================================================================

function tahianApp(initialPage, pageExtras, options) {
  const savedUser = tahianReadDemoUser();

  const requireLogin = Boolean(
    options && options.requireLogin
  );

  const loginPage = Boolean(
    options && options.loginPage
  );

  let redirectTo = null;

  if (requireLogin && !savedUser) {
    redirectTo = TAHIAN_LOGIN_PAGE;
  } else if (loginPage && savedUser) {
    redirectTo = TAHIAN_ROUTES.dashboard;
  } else if (
    savedUser &&
    savedUser.role !== 'Owner' &&
    TAHIAN_OWNER_ONLY_PAGES.includes(initialPage)
  ) {
    redirectTo = TAHIAN_ROUTES.dashboard;
  }

  if (redirectTo) {
    window.location.replace(redirectTo);
  }

  const app = {
    redirecting: Boolean(redirectTo),
    currentTab: initialPage,
    addCustomerModal: false,

    loggedIn: Boolean(savedUser),

    userRole:
      savedUser ? savedUser.role : '',

    userName:
      savedUser ? savedUser.name : '',

    username: '',
    password: '',
    showPw: false,
    error: '',

    get isOwner() {
      return (
        this.loggedIn &&
        this.userRole === 'Owner'
      );
    },

    canAccess(page) {
      return (
        !TAHIAN_OWNER_ONLY_PAGES.includes(page) ||
        this.isOwner
      );
    },

    login() {
      const username = this.username
        .trim()
        .toLowerCase();

      const account =
        TAHIAN_DEMO_ACCOUNTS[username];

      if (
        !account ||
        this.password !== account.password
      ) {
        this.error =
          'Username or password is incorrect.';

        return false;
      }

      this.error = '';
      this.userName = account.name;
      this.userRole = account.role;

      sessionStorage.setItem(
        TAHIAN_DEMO_USER,
        JSON.stringify({
          username: username,
          role: account.role,
          name: account.name
        })
      );

      sessionStorage.setItem(
        TAHIAN_DEMO_SESSION,
        'yes'
      );

      this.loggedIn = true;
      this.password = '';

      if (loginPage) {
        window.location.replace(
          TAHIAN_ROUTES.dashboard
        );

        return true;
      }

      this.$nextTick(() => {
        this.syncRoleUI();
      });

      if (!this.canAccess(initialPage)) {
        window.location.replace(
          TAHIAN_ROUTES.dashboard
        );
      }

      return true;
    },

    logout() {
      this.loggedIn = false;
      this.userRole = '';
      this.userName = '';
      this.username = '';
      this.password = '';
      this.error = '';

      sessionStorage.removeItem(
        TAHIAN_DEMO_USER
      );

      sessionStorage.removeItem(
        TAHIAN_DEMO_SESSION
      );

      if (requireLogin) {
        window.location.replace(
          TAHIAN_LOGIN_PAGE
        );

        return;
      }

      this.$nextTick(() => {
        this.syncRoleUI();
      });
    },

    // Update navigation and account information for each role.
    syncRoleUI() {
      document.querySelectorAll('nav a')
        .forEach((link) => {
          if (
            !TAHIAN_OWNER_ONLY_LINKS.includes(
              link.textContent.trim()
            )
          ) return;

          const visible = this.isOwner;

          link.hidden = !visible;
          link.style.display = visible ? '' : 'none';

          if (visible) {
            link.removeAttribute('aria-hidden');
          } else {
            link.setAttribute(
              'aria-hidden',
              'true'
            );
          }
        });

      const header = document.querySelector(
        'header.sticky'
      );

      const accountLabel =
        header &&
        header.querySelector(
          '.hidden.text-sm.leading-tight'
        );

      if (
        accountLabel &&
        accountLabel.children.length >= 2
      ) {
        accountLabel.children[0].textContent =
          this.userName || 'Guest';

        accountLabel.children[1].textContent =
          this.userRole || 'Not signed in';
      }
    },

    // Compatibility with older pages.
    connectLegacyLogin() {
      const userInput =
        document.getElementById('login-user');

      const passwordInput =
        document.getElementById('login-pass');

      const form =
        userInput && userInput.closest('form');

      if (
        !form ||
        !passwordInput ||
        form.hasAttribute(
          'data-tahian-shared-login'
        )
      ) return;

      form.setAttribute(
        'data-tahian-shared-login',
        'yes'
      );

      form.addEventListener(
        'submit',
        (event) => {
          event.preventDefault();
          event.stopImmediatePropagation();

          this.username = userInput.value;
          this.password = passwordInput.value;

          const ok = this.login();

          const formData =
            window.Alpine &&
            window.Alpine.$data(form);

          if (
            formData &&
            'error' in formData
          ) {
            formData.error =
              ok ? '' : this.error;
          }

          if (ok) {
            passwordInput.value = '';
          }
        },
        true
      );
    },

    init() {
      if (this.redirecting) return;

      // Recheck authentication when navigating Back or Forward.
      if (requireLogin || loginPage) {
        window.addEventListener(
          'pageshow',
          (event) => {
            if (!event.persisted) return;

            const user = tahianReadDemoUser();

            if (requireLogin && !user) {
              window.location.replace(
                TAHIAN_LOGIN_PAGE
              );
            }

            if (loginPage && user) {
              window.location.replace(
                TAHIAN_ROUTES.dashboard
              );
            }
          }
        );
      }

      this.$watch('currentTab', (page) => {
        if (page === initialPage) return;

        if (
          !Object.prototype.hasOwnProperty.call(
            TAHIAN_ROUTES,
            page
          )
        ) return;

        if (
          !this.loggedIn ||
          !this.canAccess(page)
        ) {
          this.currentTab = initialPage;
          return;
        }

        window.location.assign(
          TAHIAN_ROUTES[page]
        );
      });

      this.$watch('loggedIn', (value) => {
        if (!value) {
          sessionStorage.removeItem(
            TAHIAN_DEMO_SESSION
          );

          sessionStorage.removeItem(
            TAHIAN_DEMO_USER
          );
        } else if (!this.userRole) {
          this.logout();
        }

        this.$nextTick(() => {
          this.syncRoleUI();
        });
      });

      this.$watch('userRole', () => {
        this.$nextTick(() => {
          this.syncRoleUI();
        });
      });

      this.$nextTick(() => {
        this.connectLegacyLogin();
        this.syncRoleUI();
      });

      if (
        typeof this.pageInit === 'function'
      ) {
        this.pageInit();
      }
    }
  };

  // Preserve page-specific methods and getters.
  if (pageExtras) {
    Object.defineProperties(
      app,
      Object.getOwnPropertyDescriptors(pageExtras)
    );
  }

  return app;
}