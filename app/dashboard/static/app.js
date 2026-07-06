let token = localStorage.getItem('auth_token') || '';
let charts = {};
let currentAssignmentLicenseId = null;
let currentPricingPlanId = null;

async function api(path, opts = {}) {
    const res = await fetch(path, {
        ...opts,
        headers: { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json', ...opts.headers },
    });
    if (res.status === 401) { logout(); return null; }
    if (res.status === 204) return {};
    const data = await res.json().catch(() => ({}));
    if (!res.ok) { data.__error = true; data.__status = res.status; }
    return data;
}

async function login() {
    const pin = document.getElementById('pin-input').value;
    const res = await fetch('/api/auth/verify', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pin }),
    });
    if (res.ok) {
        const data = await res.json();
        token = data.token;
        localStorage.setItem('auth_token', token);
        document.getElementById('login-screen').style.display = 'none';
        document.getElementById('app').style.display = 'block';
        showPage('overview');
    } else {
        document.getElementById('login-error').textContent = 'Invalid code';
    }
}

function logout() {
    token = '';
    localStorage.removeItem('auth_token');
    document.getElementById('app').style.display = 'none';
    document.getElementById('login-screen').style.display = 'flex';
    document.getElementById('pin-input').value = '';
}

function showPage(name) {
    document.querySelectorAll('.page').forEach(p => p.style.display = 'none');
    document.getElementById('page-' + name).style.display = 'block';
    document.querySelectorAll('nav button').forEach(b => b.classList.toggle('active', b.dataset.page === name));
    const loaders = { overview: loadOverview, licenses: loadLicenses, assignments: loadAssignments, pricing: loadPricing, catalog: loadCatalog };
    if (loaders[name]) loaders[name]();
}

function fmtMoney(amount, currency) {
    if (amount === null || amount === undefined) return '—';
    return `${currency || ''} ${Number(amount).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`.trim();
}

function esc(s) {
    if (s === null || s === undefined) return '';
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

function chartOpts() {
    return {
        responsive: true,
        scales: {
            x: { ticks: { color: '#8b8fa3' }, grid: { color: '#2e3345' } },
            y: { ticks: { color: '#8b8fa3' }, grid: { color: '#2e3345' } },
        },
        plugins: { legend: { labels: { color: '#8b8fa3' } } },
    };
}

// ── Overview ──
async function loadOverview() {
    const groupBy = document.getElementById('spend-group-by')?.value || 'vendor';
    let [spend, utilization, renewals, deltas, renewalsSummary, monthlyPayments] = await Promise.all([
        api(`/api/analytics/spend?group_by=${groupBy}`),
        api('/api/analytics/utilization'),
        api('/api/licenses/renewals?within_days=90'),
        api('/api/analytics/price-deltas'),
        api('/api/analytics/renewals-summary'),
        api('/api/analytics/monthly-payments?months=12'),
    ]);
    if (!Array.isArray(spend)) return;
    if (!Array.isArray(utilization)) utilization = [];
    if (!Array.isArray(renewals)) renewals = [];
    if (!Array.isArray(deltas)) deltas = [];
    if (!Array.isArray(monthlyPayments)) monthlyPayments = [];
    if (!renewalsSummary || renewalsSummary.__error) renewalsSummary = null;

    const totalSpend = spend.reduce((s, r) => s + r.total, 0);
    const avgUtil = utilization.length ? Math.round(utilization.reduce((s, r) => s + r.utilization_pct, 0) / utilization.length) : 0;
    const activeCount = utilization.length;
    const soon = renewalsSummary ? renewalsSummary.within_30_days : 0;

    document.getElementById('kpi-cards').innerHTML = `
        <div class="card"><h3>Active licenses</h3><div class="value">${activeCount}</div></div>
        <div class="card"><h3>Total active spend</h3><div class="value">${fmtMoney(totalSpend, '')}</div></div>
        <div class="card"><h3>Avg. seat utilization</h3><div class="value ${avgUtil < 50 ? 'yellow' : 'green'}">${avgUtil}%</div></div>
        <div class="card"><h3>Renewals in 30 days</h3><div class="value ${soon > 0 ? 'yellow' : 'green'}">${soon}</div></div>
    `;

    renderSpendChart(spend);
    renderUtilizationChart(utilization);
    renderMonthlyPaymentsChart(monthlyPayments);

    document.getElementById('monthly-payments-body').innerHTML = monthlyPayments.length ? monthlyPayments.map(m => `
        <tr>
            <td>${esc(m.month)}</td>
            <td>${esc(m.currency)}</td>
            <td>${fmtMoney(m.total, m.currency)}</td>
        </tr>
    `).join('') : '<tr><td colspan="3" class="empty">No upcoming installments</td></tr>';

    document.getElementById('renewals-body').innerHTML = renewals.length ? renewals.map(r => `
        <tr>
            <td>${esc(r.vendor_name)}</td>
            <td>${esc(r.product_name)} / ${esc(r.plan_name)}</td>
            <td>${esc(r.renewal_date)}</td>
            <td>${r.seats_used}/${r.seats_total}</td>
            <td>${fmtMoney(r.purchased_price, r.currency)}</td>
        </tr>
    `).join('') : '<tr><td colspan="5" class="empty">No renewals in the next 90 days</td></tr>';

    document.getElementById('price-delta-body').innerHTML = deltas.length ? deltas.map(d => `
        <tr>
            <td>${esc(d.vendor_name)}</td>
            <td>${esc(d.product_name)} / ${esc(d.plan_name)}</td>
            <td>${fmtMoney(d.purchased_price, d.currency)}</td>
            <td>${fmtMoney(d.current_market_price, d.currency)}</td>
            <td>${esc(d.provider_name)}</td>
            <td class="${d.delta > 0 ? 'red' : d.delta < 0 ? 'green' : ''}">${d.delta > 0 ? '+' : ''}${fmtMoney(d.delta, d.currency)} (${d.delta_pct}%)</td>
            <td>${esc(d.current_price_date)}</td>
        </tr>
    `).join('') : '<tr><td colspan="7" class="empty">No market price observations logged yet</td></tr>';
}

function renderSpendChart(spend) {
    if (charts.spend) charts.spend.destroy();
    charts.spend = new Chart(document.getElementById('spend-chart'), {
        type: 'bar',
        data: { labels: spend.map(s => s.label), datasets: [{ label: 'Spend', data: spend.map(s => s.total), backgroundColor: '#6c5ce7' }] },
        options: chartOpts(),
    });
}

function renderMonthlyPaymentsChart(monthlyPayments) {
    if (charts.monthlyPayments) charts.monthlyPayments.destroy();
    const months = [...new Set(monthlyPayments.map(m => m.month))].sort();
    const currencies = [...new Set(monthlyPayments.map(m => m.currency))];
    const colors = ['#6c5ce7', '#00b894', '#fdcb6e', '#e17055', '#74b9ff'];
    const datasets = currencies.map((cur, i) => {
        const byMonth = {};
        monthlyPayments.filter(m => m.currency === cur).forEach(m => { byMonth[m.month] = m.total; });
        return {
            label: cur,
            data: months.map(mo => byMonth[mo] ?? 0),
            backgroundColor: colors[i % colors.length],
        };
    });
    charts.monthlyPayments = new Chart(document.getElementById('monthly-payments-chart'), {
        type: 'bar',
        data: { labels: months, datasets },
        options: chartOpts(),
    });
}

function renderUtilizationChart(utilization) {
    if (charts.util) charts.util.destroy();
    charts.util = new Chart(document.getElementById('utilization-chart'), {
        type: 'bar',
        data: {
            labels: utilization.map(u => u.plan_name),
            datasets: [{ label: 'Utilization %', data: utilization.map(u => u.utilization_pct), backgroundColor: utilization.map(u => u.utilization_pct < 50 ? '#fdcb6e' : '#00b894') }],
        },
        options: { ...chartOpts(), indexAxis: 'y' },
    });
}

// ── Licenses ──
async function loadLicenses() {
    const [licenses, plans, providers] = await Promise.all([api('/api/licenses'), api('/api/plans'), api('/api/providers')]);
    if (!Array.isArray(licenses) || !Array.isArray(plans) || !Array.isArray(providers)) return;

    const planSelect = document.getElementById('license-plan-id');
    planSelect.innerHTML = plans.map(p => `<option value="${p.id}">${esc(p.vendor_name)} — ${esc(p.product_name)} — ${esc(p.name)}</option>`).join('');
    window.__licensePlansCache = plans;

    const providerSelect = document.getElementById('license-provider-id');
    providerSelect.innerHTML = '<option value="">— Direct from vendor —</option>' +
        providers.map(p => `<option value="${p.id}">${esc(p.name)}</option>`).join('');

    window.__licensesCache = licenses;
    document.getElementById('licenses-body').innerHTML = licenses.length ? licenses.map(l => `
        <tr data-license-row="${l.id}">
            <td>${esc(l.vendor_name)}</td>
            <td>${esc(l.product_name)}</td>
            <td>${esc(l.plan_name)}</td>
            <td>${esc(l.provider_name) || 'Direct'}</td>
            <td>${l.seats_used}/${l.seats_total}</td>
            <td>${fmtMoney(l.purchased_price, l.currency)}</td>
            <td>${esc(l.renewal_date) || '—'}</td>
            <td><span class="badge ${l.status}">${l.status}</span></td>
            <td>
                <button class="btn btn-secondary btn-small" onclick="editLicense(${l.id})">Edit</button>
                <button class="btn btn-danger btn-small" onclick="deleteLicense(${l.id})">Delete</button>
            </td>
            <td>${l.installment_months > 1 ? `<button class="btn btn-secondary btn-small" onclick="toggleSchedule(${l.id})">Schedule (${l.installment_months})</button>` : ''}</td>
        </tr>
    `).join('') : '<tr><td colspan="10" class="empty">No licenses yet</td></tr>';
}

async function toggleSchedule(id) {
    const existing = document.getElementById(`schedule-row-${id}`);
    if (existing) { existing.remove(); return; }
    const row = document.querySelector(`tr[data-license-row="${id}"]`);
    if (!row) return;
    const installments = await api(`/api/licenses/${id}/installments`);
    if (!Array.isArray(installments)) return;
    const scheduleRow = document.createElement('tr');
    scheduleRow.id = `schedule-row-${id}`;
    scheduleRow.innerHTML = `<td colspan="10"><table class="compact-table"><thead><tr><th>#</th><th>Due date</th><th>Amount</th></tr></thead><tbody>${
        installments.length
            ? installments.map(i => `<tr><td>${i.number}</td><td>${esc(i.due_date)}</td><td>${fmtMoney(i.amount, i.currency)}</td></tr>`).join('')
            : '<tr><td colspan="3" class="empty">No schedule (missing purchase date or price)</td></tr>'
    }</tbody></table></td>`;
    row.after(scheduleRow);
}

function onLicensePlanChange() {
    const planId = parseInt(document.getElementById('license-plan-id').value);
    const plan = (window.__licensePlansCache || []).find(p => p.id === planId);
    if (plan) document.getElementById('license-currency').value = plan.currency;
}

function editLicense(id) {
    const l = (window.__licensesCache || []).find(x => x.id === id);
    if (!l) return;
    document.getElementById('license-id').value = l.id;
    document.getElementById('license-plan-id').value = l.plan_id;
    document.getElementById('license-seats').value = l.seats_total;
    document.getElementById('license-purchase-date').value = l.purchase_date || '';
    document.getElementById('license-renewal-date').value = l.renewal_date || '';
    document.getElementById('license-price').value = l.purchased_price ?? '';
    document.getElementById('license-currency').value = l.currency || 'USD';
    document.getElementById('license-installments').value = l.installment_months || 1;
    document.getElementById('license-provider-id').value = l.provider_id || '';
    document.getElementById('license-source-url').value = l.source_url || '';
    document.getElementById('license-contract-ref').value = l.contract_ref || '';
    document.getElementById('license-status').value = l.status;
    document.getElementById('license-auto-renew').checked = !!l.auto_renew;
    document.getElementById('license-notes').value = l.notes || '';
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

function resetLicenseForm() {
    document.getElementById('license-form').reset();
    document.getElementById('license-id').value = '';
    document.getElementById('license-seats').value = 1;
}

async function saveLicense(event) {
    event.preventDefault();
    const id = document.getElementById('license-id').value;
    const payload = {
        plan_id: parseInt(document.getElementById('license-plan-id').value),
        seats_total: parseInt(document.getElementById('license-seats').value),
        purchase_date: document.getElementById('license-purchase-date').value || null,
        renewal_date: document.getElementById('license-renewal-date').value || null,
        purchased_price: document.getElementById('license-price').value ? parseFloat(document.getElementById('license-price').value) : null,
        currency: document.getElementById('license-currency').value || 'USD',
        installment_months: parseInt(document.getElementById('license-installments').value) || 1,
        provider_id: document.getElementById('license-provider-id').value ? parseInt(document.getElementById('license-provider-id').value) : null,
        source_url: document.getElementById('license-source-url').value || null,
        contract_ref: document.getElementById('license-contract-ref').value || null,
        status: document.getElementById('license-status').value,
        auto_renew: document.getElementById('license-auto-renew').checked,
        notes: document.getElementById('license-notes').value || null,
    };
    const msg = document.getElementById('license-msg');
    const res = id
        ? await api(`/api/licenses/${id}`, { method: 'PUT', body: JSON.stringify(payload) })
        : await api('/api/licenses', { method: 'POST', body: JSON.stringify(payload) });
    if (res && !res.__error) {
        msg.className = 'form-msg success';
        msg.textContent = 'Saved';
        resetLicenseForm();
        loadLicenses();
    } else {
        msg.className = 'form-msg error';
        msg.textContent = 'Error saving license';
    }
    return false;
}

async function deleteLicense(id) {
    if (!confirm('Delete this license?')) return;
    const res = await api(`/api/licenses/${id}`, { method: 'DELETE' });
    if (res && res.__error) alert('Could not delete this license.');
    loadLicenses();
}

// ── Assignments ──
async function loadAssignments() {
    const licenses = await api('/api/licenses');
    if (!Array.isArray(licenses)) return;
    const select = document.getElementById('assignment-license-select');
    select.innerHTML = licenses.map(l => `<option value="${l.id}">${esc(l.vendor_name)} — ${esc(l.product_name)} — ${esc(l.plan_name)} (${l.seats_used}/${l.seats_total})</option>`).join('');
    window.__licensesForAssign = licenses;
    document.getElementById('assign-date').value = new Date().toISOString().slice(0, 10);
    if (licenses.length) loadAssignmentsForLicense();
}

function toggleAssignFields() {
    const type = document.getElementById('assign-type').value;
    document.getElementById('assign-user-name-field').style.display = type === 'user' ? '' : 'none';
    document.getElementById('assign-user-email-field').style.display = type === 'user' ? '' : 'none';
    document.getElementById('assign-desktop-field').style.display = type === 'desktop' ? '' : 'none';
}

async function loadAssignmentsForLicense() {
    const licenseId = parseInt(document.getElementById('assignment-license-select').value);
    if (!licenseId) return;
    currentAssignmentLicenseId = licenseId;
    const license = (window.__licensesForAssign || []).find(l => l.id === licenseId);
    if (license) {
        document.getElementById('assignment-occupancy').textContent = `${license.seats_used} of ${license.seats_total} seats used`;
    }

    const all = await api(`/api/licenses/${licenseId}/assignments`);
    if (!Array.isArray(all)) return;
    const active = all.filter(a => !a.unassigned_date);
    const history = all.filter(a => a.unassigned_date);

    document.getElementById('active-assignments-body').innerHTML = active.length ? active.map(a => `
        <tr>
            <td>${esc(a.assigned_to_type === 'user' ? (a.user_name || a.user_email || '—') : a.desktop_name || '—')}</td>
            <td>${esc(a.department) || '—'}</td>
            <td>${esc(a.assigned_date)}</td>
            <td><button class="btn btn-danger btn-small" onclick="unassignSeat(${a.id})">Unassign</button></td>
        </tr>
    `).join('') : '<tr><td colspan="4" class="empty">No active assignments</td></tr>';

    document.getElementById('assignment-history-body').innerHTML = history.length ? history.map(a => `
        <tr>
            <td>${esc(a.assigned_to_type === 'user' ? (a.user_name || a.user_email || '—') : a.desktop_name || '—')}</td>
            <td>${esc(a.department) || '—'}</td>
            <td>${esc(a.assigned_date)}</td>
            <td>${esc(a.unassigned_date)}</td>
        </tr>
    `).join('') : '<tr><td colspan="4" class="empty">No history yet</td></tr>';
}

async function createAssignment(event) {
    event.preventDefault();
    if (!currentAssignmentLicenseId) return false;
    const type = document.getElementById('assign-type').value;
    const payload = {
        license_asset_id: currentAssignmentLicenseId,
        assigned_to_type: type,
        user_name: type === 'user' ? document.getElementById('assign-user-name').value || null : null,
        user_email: type === 'user' ? document.getElementById('assign-user-email').value || null : null,
        desktop_name: type === 'desktop' ? document.getElementById('assign-desktop-name').value || null : null,
        department: document.getElementById('assign-department').value || null,
        assigned_date: document.getElementById('assign-date').value,
        notes: document.getElementById('assign-notes').value || null,
    };
    const msg = document.getElementById('assignment-msg');
    const res = await api('/api/assignments', { method: 'POST', body: JSON.stringify(payload) });
    if (res && !res.__error) {
        msg.className = 'form-msg success';
        msg.textContent = 'Assigned';
        document.getElementById('assignment-form').reset();
        document.getElementById('assign-date').value = new Date().toISOString().slice(0, 10);
        loadAssignments();
    } else {
        msg.className = 'form-msg error';
        msg.textContent = res && res.detail ? res.detail : 'Error creating assignment';
    }
    return false;
}

async function unassignSeat(id) {
    await api(`/api/assignments/${id}/unassign`, { method: 'POST' });
    loadAssignmentsForLicense();
    loadAssignments();
}

// ── Pricing ──
async function loadPricing() {
    const [plans, providers] = await Promise.all([api('/api/plans'), api('/api/providers')]);
    if (!Array.isArray(plans) || !Array.isArray(providers)) return;
    const select = document.getElementById('pricing-plan-select');
    select.innerHTML = plans.map(p => `<option value="${p.id}">${esc(p.vendor_name)} — ${esc(p.product_name)} — ${esc(p.name)}</option>`).join('');
    window.__pricingPlansCache = plans;

    const providerSelect = document.getElementById('price-provider-id');
    providerSelect.innerHTML = '<option value="">— Direct from vendor —</option>' +
        providers.map(p => `<option value="${p.id}">${esc(p.name)}</option>`).join('');

    document.getElementById('price-date').value = new Date().toISOString().slice(0, 10);
    if (plans.length) loadPricingForPlan();
}

async function loadPricingForPlan() {
    const planId = parseInt(document.getElementById('pricing-plan-select').value);
    if (!planId) return;
    currentPricingPlanId = planId;

    const plan = (window.__pricingPlansCache || []).find(p => p.id === planId);
    if (plan) document.getElementById('price-currency').value = plan.currency;

    const data = await api(`/api/plans/${planId}/price-history`);
    if (!data) return;

    const badge = document.getElementById('reverify-badge');
    badge.innerHTML = data.needs_reverify
        ? `<span class="reverify-alert">⚠ Market price last checked ${data.latest_market_observation.observed_date} — verify it's still current${data.latest_market_observation.source_url ? ` (<a href="${esc(data.latest_market_observation.source_url)}" target="_blank" style="color:inherit">source</a>)` : ''}</span>`
        : '';

    renderPriceHistoryChart(data.observations);

    document.getElementById('price-history-body').innerHTML = data.observations.length ? data.observations.slice().reverse().map(o => `
        <tr>
            <td>${esc(o.observed_date)}</td>
            <td>${labelForPriceType(o.price_type)}</td>
            <td>${fmtMoney(o.price, o.currency)}</td>
            <td>${o.source_url ? `<a href="${esc(o.source_url)}" target="_blank" style="color:var(--blue)">${esc(o.provider_name) || 'link'}</a>` : esc(o.provider_name) || 'Direct'}</td>
            <td><button class="btn btn-danger btn-small" onclick="deletePriceObservation(${o.id})">Delete</button></td>
        </tr>
    `).join('') : '<tr><td colspan="5" class="empty">No price observations yet</td></tr>';
}

function labelForPriceType(t) {
    return { purchased: 'Purchased', list: 'Vendor list', reseller_quote: 'Reseller quote', store_page: 'Store page' }[t] || t;
}

function renderPriceHistoryChart(observations) {
    if (charts.priceHistory) charts.priceHistory.destroy();
    const dates = [...new Set(observations.map(o => o.observed_date))].sort();
    const types = ['purchased', 'list', 'reseller_quote', 'store_page'];
    const colors = { purchased: '#00b894', list: '#74b9ff', reseller_quote: '#fdcb6e', store_page: '#e17055' };
    const datasets = types.map(t => {
        const byDate = {};
        observations.filter(o => o.price_type === t).forEach(o => { byDate[o.observed_date] = o.price; });
        if (!Object.keys(byDate).length) return null;
        return {
            label: labelForPriceType(t),
            data: dates.map(d => (d in byDate ? byDate[d] : null)),
            borderColor: colors[t],
            backgroundColor: colors[t],
            spanGaps: true,
        };
    }).filter(Boolean);

    charts.priceHistory = new Chart(document.getElementById('price-history-chart'), {
        type: 'line',
        data: { labels: dates, datasets },
        options: chartOpts(),
    });
}

async function createPriceObservation(event) {
    event.preventDefault();
    if (!currentPricingPlanId) return false;
    const payload = {
        plan_id: currentPricingPlanId,
        price: parseFloat(document.getElementById('price-value').value),
        currency: document.getElementById('price-currency').value || 'USD',
        price_type: document.getElementById('price-type').value,
        observed_date: document.getElementById('price-date').value,
        provider_id: document.getElementById('price-provider-id').value ? parseInt(document.getElementById('price-provider-id').value) : null,
        source_url: document.getElementById('price-source-url').value || null,
        notes: document.getElementById('price-notes').value || null,
    };
    const msg = document.getElementById('price-msg');
    const res = await api('/api/prices', { method: 'POST', body: JSON.stringify(payload) });
    if (res && !res.__error) {
        msg.className = 'form-msg success';
        msg.textContent = 'Price logged';
        document.getElementById('price-form').reset();
        document.getElementById('price-date').value = new Date().toISOString().slice(0, 10);
        loadPricingForPlan();
    } else {
        msg.className = 'form-msg error';
        msg.textContent = 'Error logging price';
    }
    return false;
}

async function deletePriceObservation(id) {
    if (!confirm('Delete this price entry?')) return;
    await api(`/api/prices/${id}`, { method: 'DELETE' });
    loadPricingForPlan();
}

// ── Catalog ──
async function loadCatalog() {
    const [vendors, products, plans, providers] = await Promise.all([
        api('/api/vendors'), api('/api/products'), api('/api/plans'), api('/api/providers'),
    ]);
    if (!Array.isArray(vendors) || !Array.isArray(products) || !Array.isArray(plans) || !Array.isArray(providers)) return;

    window.__vendorsCache = vendors;
    window.__productsCache = products;
    window.__plansCache = plans;
    window.__providersCache = providers;

    document.getElementById('providers-body').innerHTML = providers.length ? providers.map(p => `
        <tr>
            <td>${esc(p.name)}${p.region ? ` <small style="color:var(--text2)">(${esc(p.region)})</small>` : ''}</td>
            <td>${p.website ? `<a href="${esc(p.website)}" target="_blank" style="color:var(--blue)">site</a>` : ''}</td>
            <td><button class="btn btn-secondary btn-small" onclick="editProvider(${p.id})">Edit</button>
                <button class="btn btn-danger btn-small" onclick="deleteProvider(${p.id})">Delete</button></td>
        </tr>
    `).join('') : '<tr><td colspan="3" class="empty">No providers yet</td></tr>';

    document.getElementById('vendors-body').innerHTML = vendors.length ? vendors.map(v => `
        <tr>
            <td>${esc(v.name)} <small style="color:var(--text2)">(${esc(v.currency)})</small></td>
            <td>${v.website ? `<a href="${esc(v.website)}" target="_blank" style="color:var(--blue)">site</a>` : ''}</td>
            <td><button class="btn btn-secondary btn-small" onclick="editVendor(${v.id})">Edit</button>
                <button class="btn btn-danger btn-small" onclick="deleteVendor(${v.id})">Delete</button></td>
        </tr>
    `).join('') : '<tr><td colspan="3" class="empty">No vendors yet</td></tr>';

    const vendorSelect = document.getElementById('product-vendor-id');
    vendorSelect.innerHTML = vendors.map(v => `<option value="${v.id}">${esc(v.name)}</option>`).join('');

    document.getElementById('products-body').innerHTML = products.length ? products.map(p => `
        <tr>
            <td>${esc(p.vendor_name)} / ${esc(p.name)}</td>
            <td>${esc(p.category) || '—'}</td>
            <td><button class="btn btn-secondary btn-small" onclick="editProduct(${p.id})">Edit</button>
                <button class="btn btn-danger btn-small" onclick="deleteProduct(${p.id})">Delete</button></td>
        </tr>
    `).join('') : '<tr><td colspan="3" class="empty">No products yet</td></tr>';

    const productSelect = document.getElementById('plan-product-id');
    productSelect.innerHTML = products.map(p => `<option value="${p.id}">${esc(p.vendor_name)} — ${esc(p.name)}</option>`).join('');

    document.getElementById('plans-body').innerHTML = plans.length ? plans.map(pl => `
        <tr>
            <td>${esc(pl.vendor_name)} / ${esc(pl.product_name)} / ${esc(pl.name)}</td>
            <td>${esc(pl.license_type)} · ${esc(pl.currency)}</td>
            <td><button class="btn btn-secondary btn-small" onclick="editPlan(${pl.id})">Edit</button>
                <button class="btn btn-danger btn-small" onclick="deletePlan(${pl.id})">Delete</button></td>
        </tr>
    `).join('') : '<tr><td colspan="3" class="empty">No plans yet</td></tr>';
}

function resetVendorForm() {
    document.getElementById('vendor-form').reset();
    document.getElementById('vendor-id').value = '';
    document.getElementById('vendor-currency').value = 'USD';
}

function editVendor(id) {
    const v = (window.__vendorsCache || []).find(x => x.id === id);
    if (!v) return;
    document.getElementById('vendor-id').value = v.id;
    document.getElementById('vendor-name').value = v.name;
    document.getElementById('vendor-website').value = v.website || '';
    document.getElementById('vendor-currency').value = v.currency || 'USD';
    document.getElementById('vendor-notes').value = v.notes || '';
}

async function saveVendor(event) {
    event.preventDefault();
    const id = document.getElementById('vendor-id').value;
    const payload = {
        name: document.getElementById('vendor-name').value,
        website: document.getElementById('vendor-website').value || null,
        currency: document.getElementById('vendor-currency').value || 'USD',
        notes: document.getElementById('vendor-notes').value || null,
    };
    const res = id
        ? await api(`/api/vendors/${id}`, { method: 'PUT', body: JSON.stringify(payload) })
        : await api('/api/vendors', { method: 'POST', body: JSON.stringify(payload) });
    if (res && !res.__error) { resetVendorForm(); loadCatalog(); }
    return false;
}

async function deleteVendor(id) {
    if (!confirm('Delete this vendor? (Fails if products still reference it.)')) return;
    const res = await api(`/api/vendors/${id}`, { method: 'DELETE' });
    if (res && res.__error) alert('Could not delete: this vendor still has products.');
    loadCatalog();
}

function resetProviderForm() {
    document.getElementById('provider-form').reset();
    document.getElementById('provider-id').value = '';
}

function editProvider(id) {
    const p = (window.__providersCache || []).find(x => x.id === id);
    if (!p) return;
    document.getElementById('provider-id').value = p.id;
    document.getElementById('provider-name').value = p.name;
    document.getElementById('provider-website').value = p.website || '';
    document.getElementById('provider-region').value = p.region || '';
    document.getElementById('provider-notes').value = p.notes || '';
}

async function saveProvider(event) {
    event.preventDefault();
    const id = document.getElementById('provider-id').value;
    const payload = {
        name: document.getElementById('provider-name').value,
        website: document.getElementById('provider-website').value || null,
        region: document.getElementById('provider-region').value || null,
        notes: document.getElementById('provider-notes').value || null,
    };
    const res = id
        ? await api(`/api/providers/${id}`, { method: 'PUT', body: JSON.stringify(payload) })
        : await api('/api/providers', { method: 'POST', body: JSON.stringify(payload) });
    if (res && !res.__error) { resetProviderForm(); loadCatalog(); }
    return false;
}

async function deleteProvider(id) {
    if (!confirm('Delete this provider? (Fails if licenses or prices still reference it.)')) return;
    const res = await api(`/api/providers/${id}`, { method: 'DELETE' });
    if (res && res.__error) alert('Could not delete: this provider is still referenced by a license or price entry.');
    loadCatalog();
}

function resetProductForm() {
    document.getElementById('product-form').reset();
    document.getElementById('product-id').value = '';
}

function editProduct(id) {
    const p = (window.__productsCache || []).find(x => x.id === id);
    if (!p) return;
    document.getElementById('product-id').value = p.id;
    document.getElementById('product-vendor-id').value = p.vendor_id;
    document.getElementById('product-name').value = p.name;
    document.getElementById('product-category').value = p.category || '';
    document.getElementById('product-notes').value = p.notes || '';
}

async function saveProduct(event) {
    event.preventDefault();
    const id = document.getElementById('product-id').value;
    const payload = {
        vendor_id: parseInt(document.getElementById('product-vendor-id').value),
        name: document.getElementById('product-name').value,
        category: document.getElementById('product-category').value || null,
        notes: document.getElementById('product-notes').value || null,
    };
    const res = id
        ? await api(`/api/products/${id}`, { method: 'PUT', body: JSON.stringify(payload) })
        : await api('/api/products', { method: 'POST', body: JSON.stringify(payload) });
    if (res && !res.__error) { resetProductForm(); loadCatalog(); }
    return false;
}

async function deleteProduct(id) {
    if (!confirm('Delete this product? (Fails if plans still reference it.)')) return;
    const res = await api(`/api/products/${id}`, { method: 'DELETE' });
    if (res && res.__error) alert('Could not delete: this product still has plans.');
    loadCatalog();
}

function resetPlanForm() {
    document.getElementById('plan-form').reset();
    document.getElementById('plan-id').value = '';
}

function editPlan(id) {
    const pl = (window.__plansCache || []).find(x => x.id === id);
    if (!pl) return;
    document.getElementById('plan-id').value = pl.id;
    document.getElementById('plan-product-id').value = pl.product_id;
    document.getElementById('plan-name').value = pl.name;
    document.getElementById('plan-license-type').value = pl.license_type;
    document.getElementById('plan-billing-term').value = pl.billing_term;
    document.getElementById('plan-seat-unit').value = pl.seat_unit;
    document.getElementById('plan-notes').value = pl.notes || '';
}

async function savePlan(event) {
    event.preventDefault();
    const id = document.getElementById('plan-id').value;
    const payload = {
        product_id: parseInt(document.getElementById('plan-product-id').value),
        name: document.getElementById('plan-name').value,
        license_type: document.getElementById('plan-license-type').value,
        billing_term: document.getElementById('plan-billing-term').value,
        seat_unit: document.getElementById('plan-seat-unit').value,
        notes: document.getElementById('plan-notes').value || null,
    };
    const res = id
        ? await api(`/api/plans/${id}`, { method: 'PUT', body: JSON.stringify(payload) })
        : await api('/api/plans', { method: 'POST', body: JSON.stringify(payload) });
    if (res && !res.__error) { resetPlanForm(); loadCatalog(); }
    return false;
}

async function deletePlan(id) {
    if (!confirm('Delete this plan? (Fails if licenses still reference it.)')) return;
    const res = await api(`/api/plans/${id}`, { method: 'DELETE' });
    if (res && res.__error) alert('Could not delete: this plan still has licenses.');
    loadCatalog();
}

// ── Init ──
document.getElementById('pin-input').addEventListener('keydown', e => { if (e.key === 'Enter') login(); });

if (token) {
    api('/api/vendors').then(data => {
        if (data && !data.__error) {
            document.getElementById('login-screen').style.display = 'none';
            document.getElementById('app').style.display = 'block';
            showPage('overview');
        } else {
            logout();
        }
    });
}
