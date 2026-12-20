const state = { records: [], source: '', summary: null };

const el = (id) => document.getElementById(id);
const fmt = (n) => {
  if (n === null || n === undefined || Number.isNaN(n)) return 'unknown';
  const num = Number(n);
  return num.toLocaleString('en-US');
};
const fmtCost = (n) => {
  if (n === null || n === undefined || Number.isNaN(n)) return 'unknown';
  return '$' + Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
};

function setMessage(text, kind = '') {
  const m = el('message');
  m.textContent = text || '';
  m.className = 'message ' + kind;
  const pill = el('status-pill');
  pill.textContent = kind === 'error' ? 'Error' : (kind === 'ok' ? 'Loaded' : 'Ready');
  pill.className = 'pill' + (kind === 'error' ? ' error' : '');
}

async function api(path, options) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok || data.ok === false) {
    throw new Error(data.detail || data.error || ('Request failed (' + res.status + ')'));
  }
  return data;
}

function currentFilters() {
  return {
    model: el('model-filter').value,
    from: el('from-date').value,
    to: el('to-date').value,
  };
}

function applyFilters(records) {
  const { model, from, to } = currentFilters();
  return records.filter((r) => {
    if (model !== 'all' && r.model !== model) return false;
    const d = r.date || '';
    const hasDate = d && d !== 'unknown';
    if (from) {
      if (!hasDate) return false; // unknown date cannot be placed in a date range
      if (d < from) return false;
    }
    if (to) {
      if (!hasDate) return false;
      if (d > to) return false;
    }
    return true;
  });
}

function aggregate(records) {
  const sum = (arr, key) => arr.reduce((a, r) => a + (Number(r[key]) || 0), 0);
  const prompt = sum(records, 'prompt_tokens');
  const completion = sum(records, 'completion_tokens');
  const total = sum(records, 'total_tokens');
  const requests = sum(records, 'requests');
  const costs = records.map(r => r.cost).filter(v => v !== null && v !== undefined && v !== '');
  const cost = costs.length ? costs.reduce((a, v) => a + Number(v), 0) : null;

  const byModel = {};
  const byDay = {};
  for (const r of records) {
    const m = r.model || 'unknown';
    byModel[m] = byModel[m] || { model: m, total_tokens: 0, prompt_tokens: 0, completion_tokens: 0, requests: 0, cost: 0, costKnown: false };
    byModel[m].total_tokens += Number(r.total_tokens) || 0;
    byModel[m].prompt_tokens += Number(r.prompt_tokens) || 0;
    byModel[m].completion_tokens += Number(r.completion_tokens) || 0;
    byModel[m].requests += Number(r.requests) || 0;
    if (r.cost !== null && r.cost !== undefined) { byModel[m].cost += Number(r.cost); byModel[m].costKnown = true; }

    const day = r.date || 'unknown';
    byDay[day] = byDay[day] || { date: day, total_tokens: 0, prompt_tokens: 0, completion_tokens: 0, requests: 0 };
    byDay[day].total_tokens += Number(r.total_tokens) || 0;
    byDay[day].prompt_tokens += Number(r.prompt_tokens) || 0;
    byDay[day].completion_tokens += Number(r.completion_tokens) || 0;
    byDay[day].requests += Number(r.requests) || 0;
  }
  const models = Object.values(byModel).map(m => ({...m, cost: m.costKnown ? m.cost : null})).sort((a,b) => b.total_tokens - a.total_tokens);
  const days = Object.values(byDay).sort((a,b) => {
    if (a.date === 'unknown') return 1;
    if (b.date === 'unknown') return -1;
    return a.date.localeCompare(b.date);
  });
  return {
    totals: { records: records.length, requests, prompt_tokens: prompt, completion_tokens: completion, total_tokens: total, cost },
    by_model: models,
    by_day: days,
  };
}

function renderKpis(summary) {
  const t = summary.totals;
  el('kpi-total').textContent = fmt(t.total_tokens);
  el('kpi-prompt').textContent = fmt(t.prompt_tokens);
  el('kpi-completion').textContent = fmt(t.completion_tokens);
  el('kpi-requests').textContent = fmt(t.requests);
  el('kpi-records').textContent = fmt(t.records) + ' records';
  el('kpi-cost').textContent = fmtCost(t.cost);
  el('kpi-cost-note').textContent = t.cost === null ? 'no cost field found' : 'from loaded data';
  const known = (t.prompt_tokens || 0) + (t.completion_tokens || 0);
  el('kpi-total-note').textContent = t.total_tokens === 0 && known === 0 ? 'no token values found' : 'prompt + completion';
}

function renderModelFilter(records) {
  const select = el('model-filter');
  const current = select.value;
  const models = Array.from(new Set(records.map(r => r.model || 'unknown'))).sort();
  select.innerHTML = '<option value="all">All models</option>' + models.map(m => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join('');
  if (models.includes(current)) select.value = current;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
}

function renderBars(models) {
  const wrap = el('model-bars');
  if (!models.length) { wrap.innerHTML = '<div class="empty">No model data.</div>'; return; }
  const max = Math.max(...models.map(m => Number(m.total_tokens) || 0), 1);
  wrap.innerHTML = models.slice(0, 12).map(m => {
    const val = Number(m.total_tokens) || 0;
    const pct = (val / max) * 100;
    return `<div class="bar-row">
      <div class="bar-name" title="${escapeHtml(m.model)}">${escapeHtml(m.model)}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
      <div class="bar-val">${fmt(val)}</div>
    </div>`;
  }).join('');
}

function renderTrend(days) {
  const svg = el('trend-chart');
  const W = 760, H = 300, pad = {l: 52, r: 18, t: 16, b: 34};
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;
  if (!days.length) {
    svg.innerHTML = `<text x="${W/2}" y="${H/2}" text-anchor="middle" fill="#5d6c72" font-size="14">No trend data yet</text>`;
    return;
  }
  const maxY = Math.max(...days.map(d => Math.max(Number(d.total_tokens)||0, Number(d.prompt_tokens)||0, Number(d.completion_tokens)||0)), 1);
  const x = (i) => pad.l + (days.length === 1 ? innerW/2 : (i * innerW / (days.length - 1)));
  const y = (v) => pad.t + innerH - ((Number(v)||0) / maxY) * innerH;

  const line = (key) => days.map((d,i) => `${i===0?'M':'L'} ${x(i).toFixed(1)} ${y(d[key]).toFixed(1)}`).join(' ');
  const yTicks = 4;
  let grid = '';
  for (let i=0;i<=yTicks;i++) {
    const v = (maxY / yTicks) * i;
    const yy = y(v);
    grid += `<line x1="${pad.l}" y1="${yy}" x2="${W-pad.r}" y2="${yy}" stroke="#e6ecea" stroke-width="1"/>`;
    grid += `<text x="${pad.l-8}" y="${yy+4}" text-anchor="end" fill="#5d6c72" font-size="11">${fmt(Math.round(v))}</text>`;
  }
  const labelEvery = Math.ceil(days.length / 8);
  let labels = '';
  days.forEach((d,i) => {
    if (i % labelEvery !== 0 && i !== days.length - 1) return;
    const label = d.date === 'unknown' ? 'unknown' : d.date.slice(5);
    labels += `<text x="${x(i)}" y="${H-8}" text-anchor="middle" fill="#5d6c72" font-size="11">${escapeHtml(label)}</text>`;
  });

  svg.innerHTML = `
    ${grid}
    <path d="${line('prompt_tokens')}" fill="none" stroke="#7aaea3" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="${line('completion_tokens')}" fill="none" stroke="#d9a441" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="${line('total_tokens')}" fill="none" stroke="#1f7a6b" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
    ${days.map((d,i) => `<circle cx="${x(i)}" cy="${y(d.total_tokens)}" r="3" fill="#1f7a6b"><title>${escapeHtml(d.date)}: ${fmt(d.total_tokens)} tokens</title></circle>`).join('')}
    ${labels}
  `;
}

function renderTable(records) {
  const body = el('records-body');
  el('table-count').textContent = records.length + ' rows';
  if (!records.length) {
    body.innerHTML = '<tr><td colspan="9" class="empty">No records match the current filters.</td></tr>';
    return;
  }
  const rows = records.slice(0, 500);
  body.innerHTML = rows.map(r => `
    <tr>
      <td>${escapeHtml(r.date || 'unknown')}</td>
      <td>${escapeHtml(r.model || 'unknown')}</td>
      <td>${escapeHtml(r.provider || 'unknown')}</td>
      <td class="num">${fmt(r.prompt_tokens)}</td>
      <td class="num">${fmt(r.completion_tokens)}</td>
      <td class="num">${fmt(r.total_tokens)}</td>
      <td class="num">${fmtCost(r.cost)}</td>
      <td class="num">${fmt(r.requests)}</td>
      <td title="${escapeHtml(r.source || '')}">${escapeHtml((r.source || '').split(/[\\/]/).pop() || '-')}</td>
    </tr>
  `).join('') + (records.length > 500 ? `<tr><td colspan="9" class="empty">Showing first 500 rows. Use Export records (CSV) for the full filtered set.</td></tr>` : '');
}

function render() {
  const filtered = applyFilters(state.records);
  const summary = aggregate(filtered);
  state.summary = summary;
  renderKpis(summary);
  renderBars(summary.by_model);
  renderTrend(summary.by_day);
  renderTable(filtered);
  el('source-label').textContent = 'Source: ' + (state.source || 'none loaded.') + (state.truncated ? ` (showing first ${state.records.length} of ${state.total_records} records)` : '');
}

function loadData(data) {
  state.records = data.records || [];
  state.source = data.source || '';
  state.truncated = !!data.truncated;
  state.total_records = data.total_records || state.records.length;
  renderModelFilter(state.records);
  render();
  const t = aggregate(state.records).totals;
  setMessage(`Loaded ${fmt(t.records)} records (${fmt(t.total_tokens)} total tokens) from ${state.source}.`, 'ok');
}

async function loadFromPath() {
  const path = el('path-input').value.trim();
  if (!path) { setMessage('Enter a local file or folder path first.', 'error'); return; }
  setMessage('Loading from path...');
  try {
    const data = await api('/api/load-path', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({path}) });
    loadData(data);
  } catch (e) { setMessage(e.message, 'error'); }
}

async function uploadFile() {
  const input = el('file-input');
  if (!input.files || !input.files[0]) { setMessage('Choose a .json or .csv file to upload.', 'error'); return; }
  const fd = new FormData();
  fd.append('file', input.files[0]);
  setMessage('Uploading and parsing file...');
  try {
    const data = await api('/api/upload', { method: 'POST', body: fd });
    loadData(data);
  } catch (e) { setMessage(e.message, 'error'); }
}

function download(name, content, type) {
  const blob = new Blob([content], {type});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

function exportSummary() {
  if (!state.summary) { setMessage('Load data before exporting.', 'error'); return; }
  download('token-summary.json', JSON.stringify({source: state.source, summary: state.summary}, null, 2), 'application/json');
}
function exportRecords() {
  const rows = applyFilters(state.records);
  if (!rows.length) { setMessage('No records to export.', 'error'); return; }
  const header = ['date','model','provider','prompt_tokens','completion_tokens','total_tokens','cost','requests','source'];
  const esc = (v) => {
    const s = v === null || v === undefined ? '' : String(v);
    return /[",\n]/.test(s) ? '"' + s.replace(/"/g,'""') + '"' : s;
  };
  const csv = [header.join(',')].concat(rows.map(r => header.map(k => esc(r[k])).join(','))).join('\n');
  download('token-records.csv', csv, 'text/csv');
}

async function init() {
  el('load-path-btn').addEventListener('click', loadFromPath);
  el('upload-btn').addEventListener('click', uploadFile);
  el('apply-filters').addEventListener('click', render);
  el('clear-filters').addEventListener('click', () => { el('model-filter').value='all'; el('from-date').value=''; el('to-date').value=''; render(); });
  el('export-json').addEventListener('click', exportSummary);
  el('export-csv').addEventListener('click', exportRecords);
  el('path-input').addEventListener('keydown', (e) => { if (e.key === 'Enter') loadFromPath(); });
  try {
    const cfg = await api('/api/config');
    if (cfg.default_path) {
      el('path-input').value = cfg.default_path;
      setMessage('Default path loaded from configuration. Click "Load path" to read it.');
    }
  } catch (e) { /* ignore */ }
}
init();

