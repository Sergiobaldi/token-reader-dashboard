const state = {
  source: 'openbot', // 'openbot' | 'files'
  openbot: null,
  files: { records: [], source: '', truncated: false, total_records: 0 },
};

const el = (id) => document.getElementById(id);
const fmt = (n) => {
  if (n === null || n === undefined || Number.isNaN(n) || n === '') return 'unknown';
  return Number(n).toLocaleString('en-US');
};
const fmtCost = (n, hasPriceData = true) => {
  if (!hasPriceData) return 'no price data';
  if (n === null || n === undefined || Number.isNaN(n) || n === '') return 'unknown';
  const num = Number(n);
  if (num === 0) return '$0.00';
  return '$' + num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 });
};
const compact = (n) => {
  const num = Number(n) || 0;
  if (Math.abs(num) >= 1_000_000_000) return (num / 1_000_000_000).toFixed(1) + 'B';
  if (Math.abs(num) >= 1_000_000) return (num / 1_000_000).toFixed(1) + 'M';
  if (Math.abs(num) >= 1_000) return (num / 1_000).toFixed(1) + 'K';
  return String(Math.round(num));
};
function escapeHtml(s) {
  return String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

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
    provider: el('provider-filter').value,
    from: el('from-date').value,
    to: el('to-date').value,
    range: el('range-filter').value,
  };
}

function inDateRange(dateStr, from, to) {
  const d = dateStr || '';
  const hasDate = d && d !== 'unknown';
  if (from) {
    if (!hasDate) return false;
    if (d < from) return false;
  }
  if (to) {
    if (!hasDate) return false;
    if (d > to) return false;
  }
  return true;
}

function filterByRange(days, range) {
  if (range === 'all') return days;
  const n = Number(range);
  if (!n || !days.length) return days;
  // keep last n days by date (based on max known date in data)
  const known = days.filter(d => d.date && d.date !== 'unknown').map(d => d.date).sort();
  if (!known.length) return days.slice(-n);
  const maxDate = known[known.length - 1];
  const dt = new Date(maxDate + 'T00:00:00');
  dt.setDate(dt.getDate() - (n - 1));
  const minDate = dt.toISOString().slice(0, 10);
  return days.filter(d => d.date === 'unknown' || d.date >= minDate);
}

/* ---------- OpenBot source ---------- */
function getOpenBotSessionsFiltered() {
  const data = state.openbot;
  if (!data) return [];
  const { model, provider, from, to } = currentFilters();
  return (data.recent_sessions_all || []).filter(s => {
    const label = (s.provider && s.provider !== 'unknown') ? `${s.provider}/${s.model_id}` : s.model_id;
    if (model !== 'all' && label !== model && s.model_id !== model) return false;
    if (provider !== 'all' && s.provider !== provider) return false;
    return inDateRange(s.date, from, to);
  });
}

function aggregateOpenBotSessions(sessions) {
  const sum = (k) => sessions.reduce((a, s) => a + (Number(s[k]) || 0), 0);
  const total_cost = sessions.reduce((a, s) => a + (Number(s.cost) || 0), 0);
  const byModel = {};
  const byDay = {};
  const byProvider = {};
  for (const s of sessions) {
    const label = (s.provider && s.provider !== 'unknown') ? `${s.provider}/${s.model_id}` : (s.model_id || 'unknown');
    const m = byModel[label] || (byModel[label] = { label, model: s.model_id || 'unknown', provider: s.provider || 'unknown', sessions:0, input_tokens:0, output_tokens:0, reasoning_tokens:0, cache_read_tokens:0, cache_write_tokens:0, total_tokens:0, cost:0 });
    m.sessions += 1; m.input_tokens += +s.input_tokens||0; m.output_tokens += +s.output_tokens||0; m.reasoning_tokens += +s.reasoning_tokens||0; m.cache_read_tokens += +s.cache_read_tokens||0; m.cache_write_tokens += +s.cache_write_tokens||0; m.total_tokens += +s.total_tokens||0; m.cost += +s.cost||0;
    const p = byProvider[s.provider || 'unknown'] || (byProvider[s.provider || 'unknown'] = { provider: s.provider || 'unknown', total_tokens:0, sessions:0 });
    p.sessions += 1; p.total_tokens += +s.total_tokens||0;
    const day = s.date || 'unknown';
    const d = byDay[day] || (byDay[day] = { date: day, sessions:0, input_tokens:0, output_tokens:0, reasoning_tokens:0, cache_read_tokens:0, cache_write_tokens:0, total_tokens:0, cost:0 });
    d.sessions += 1; d.input_tokens += +s.input_tokens||0; d.output_tokens += +s.output_tokens||0; d.reasoning_tokens += +s.reasoning_tokens||0; d.cache_read_tokens += +s.cache_read_tokens||0; d.cache_write_tokens += +s.cache_write_tokens||0; d.total_tokens += +s.total_tokens||0; d.cost += +s.cost||0;
  }
  const dayKey = (x) => x.date === 'unknown' ? '9999-99-99' : x.date;
  return {
    totals: {
      sessions: sessions.length,
      input_tokens: sum('input_tokens'),
      output_tokens: sum('output_tokens'),
      reasoning_tokens: sum('reasoning_tokens'),
      cache_read_tokens: sum('cache_read_tokens'),
      cache_write_tokens: sum('cache_write_tokens'),
      total_tokens: sum('total_tokens'),
      cost: total_cost,
      has_price_data: sessions.some(s => Number(s.cost) > 0),
    },
    by_model: Object.values(byModel).sort((a,b)=>b.total_tokens-a.total_tokens),
    by_day: Object.values(byDay).sort((a,b)=>dayKey(a).localeCompare(dayKey(b))),
    by_provider: Object.values(byProvider).sort((a,b)=>b.total_tokens-a.total_tokens),
  };
}

function renderOpenBot() {
  const data = state.openbot;
  if (!data) {
    renderEmpty();
    return;
  }
  const filtered = getOpenBotSessionsFiltered();
  const summary = aggregateOpenBotSessions(filtered);
  const { range } = currentFilters();
  const trendDays = filterByRange(summary.by_day, range);

  renderKpis({
    total: summary.totals.total_tokens,
    input: summary.totals.input_tokens,
    output: summary.totals.output_tokens,
    cacheRead: summary.totals.cache_read_tokens,
    cacheWrite: summary.totals.cache_write_tokens,
    requests: summary.totals.sessions,
    recordsLabel: summary.totals.sessions + ' sessions',
    cost: summary.totals.cost,
    hasPriceData: summary.totals.has_price_data,
    totalNote: 'input + output + cache + reasoning',
    cacheNote: summary.totals.cache_write_tokens ? `read + ${fmt(summary.totals.cache_write_tokens)} write` : 'cache read tokens',
  });
  renderModelBars(summary.by_model.map(m => ({ label: m.label, total_tokens: m.total_tokens })));
  renderTrend(trendDays, { mode: 'openbot' });
  renderOpenBotTable(filtered);
  el('source-label').textContent = `Source: OpenBot local DB (${data.source})`;
  el('last-updated').textContent = 'Last updated: ' + (data.summary?.last_updated || data.fetched_at || '-');
  el('table-title').textContent = 'Recent sessions';
  el('trend-label').textContent = `by day (${range === 'all' ? 'all' : 'last ' + range + ' days'})`;
  populateFiltersFromOpenBot(data.recent_sessions_all || []);
}

function renderOpenBotTable(sessions) {
  const head = el('table-head');
  const body = el('records-body');
  head.innerHTML = `<tr>
    <th>Date</th><th>Model</th><th>Provider</th><th>Agent</th>
    <th class="num">Input</th><th class="num">Output</th><th class="num">Cache read</th><th class="num">Total</th><th class="num">Cost</th>
  </tr>`;
  el('table-count').textContent = sessions.length + ' sessions';
  if (!sessions.length) {
    body.innerHTML = '<tr><td colspan="9" class="empty">No sessions match the current filters.</td></tr>';
    return;
  }
  const rows = sessions.slice(0, 200);
  body.innerHTML = rows.map(s => `
    <tr>
      <td title="${escapeHtml(s.created_at || '')}">${escapeHtml((s.date && s.date !== 'unknown') ? s.date : (s.created_at || 'unknown'))}</td>
      <td>${escapeHtml(s.model_id || 'unknown')}</td>
      <td>${escapeHtml(s.provider || 'unknown')}</td>
      <td>${escapeHtml(s.agent || 'unknown')}</td>
      <td class="num">${fmt(s.input_tokens)}</td>
      <td class="num">${fmt(s.output_tokens)}</td>
      <td class="num">${fmt(s.cache_read_tokens)}</td>
      <td class="num">${fmt(s.total_tokens)}</td>
      <td class="num">${Number(s.cost) > 0 ? fmtCost(s.cost, true) : '<span class="muted">no price data</span>'}</td>
    </tr>`).join('') + (sessions.length > 200 ? `<tr><td colspan="9" class="empty">Showing first 200 sessions. Narrow filters to see more.</td></tr>` : '');
}

function populateFiltersFromOpenBot(sessions) {
  const modelSel = el('model-filter');
  const providerSel = el('provider-filter');
  const curModel = modelSel.value;
  const curProvider = providerSel.value;
  const models = Array.from(new Set(sessions.map(s => (s.provider && s.provider !== 'unknown') ? `${s.provider}/${s.model_id}` : s.model_id))).filter(Boolean).sort();
  const providers = Array.from(new Set(sessions.map(s => s.provider || 'unknown'))).filter(Boolean).sort();
  modelSel.innerHTML = '<option value="all">All models</option>' + models.map(m => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join('');
  providerSel.innerHTML = '<option value="all">All providers</option>' + providers.map(p => `<option value="${escapeHtml(p)}">${escapeHtml(p)}</option>`).join('');
  if (models.includes(curModel)) modelSel.value = curModel;
  if (providers.includes(curProvider)) providerSel.value = curProvider;
}

/* ---------- Files source ---------- */
function getFilesFiltered() {
  const { model, from, to } = currentFilters();
  return (state.files.records || []).filter(r => {
    if (model !== 'all' && r.model !== model) return false;
    return inDateRange(r.date, from, to);
  });
}

function aggregateFiles(records) {
  const sum = (k) => records.reduce((a, r) => a + (Number(r[k]) || 0), 0);
  const costs = records.map(r => r.cost).filter(v => v !== null && v !== undefined && v !== '');
  const cost = costs.length ? costs.reduce((a, v) => a + Number(v), 0) : null;
  const byModel = {};
  const byDay = {};
  for (const r of records) {
    const m = r.model || 'unknown';
    byModel[m] = byModel[m] || { label: m, total_tokens: 0, prompt_tokens: 0, completion_tokens: 0, requests: 0 };
    byModel[m].total_tokens += Number(r.total_tokens) || 0;
    byModel[m].prompt_tokens += Number(r.prompt_tokens) || 0;
    byModel[m].completion_tokens += Number(r.completion_tokens) || 0;
    byModel[m].requests += Number(r.requests) || 0;
    const day = r.date || 'unknown';
    byDay[day] = byDay[day] || { date: day, total_tokens: 0, input_tokens: 0, output_tokens: 0, cache_read_tokens: 0, requests: 0 };
    byDay[day].total_tokens += Number(r.total_tokens) || 0;
    byDay[day].input_tokens += Number(r.prompt_tokens) || 0;
    byDay[day].output_tokens += Number(r.completion_tokens) || 0;
    byDay[day].requests += Number(r.requests) || 0;
  }
  const dayKey = (x) => x.date === 'unknown' ? '9999-99-99' : x.date;
  return {
    totals: {
      records: records.length,
      requests: sum('requests'),
      input_tokens: sum('prompt_tokens'),
      output_tokens: sum('completion_tokens'),
      cache_read_tokens: 0,
      cache_write_tokens: 0,
      total_tokens: sum('total_tokens'),
      cost: cost,
      has_price_data: cost !== null,
    },
    by_model: Object.values(byModel).sort((a,b)=>b.total_tokens-a.total_tokens),
    by_day: Object.values(byDay).sort((a,b)=>dayKey(a).localeCompare(dayKey(b))),
  };
}

function renderFiles() {
  const filtered = getFilesFiltered();
  const summary = aggregateFiles(filtered);
  const { range } = currentFilters();
  const trendDays = filterByRange(summary.by_day, range);

  renderKpis({
    total: summary.totals.total_tokens,
    input: summary.totals.input_tokens,
    output: summary.totals.output_tokens,
    cacheRead: 0,
    cacheWrite: 0,
    requests: summary.totals.requests,
    recordsLabel: summary.totals.records + ' records',
    cost: summary.totals.cost,
    hasPriceData: summary.totals.has_price_data,
    totalNote: 'prompt + completion',
    cacheNote: 'not in file source',
  });
  renderModelBars(summary.by_model.map(m => ({ label: m.label, total_tokens: m.total_tokens })));
  renderTrend(trendDays, { mode: 'files' });
  renderFilesTable(filtered);
  el('source-label').textContent = 'Source: ' + (state.files.source || 'none loaded.') + (state.files.truncated ? ` (showing first ${state.files.records.length} of ${state.files.total_records})` : '');
  el('last-updated').textContent = 'Last updated: ' + (state.files.loaded_at || '-');
  el('table-title').textContent = 'Records';
  el('trend-label').textContent = `by day (${range === 'all' ? 'all' : 'last ' + range + ' days'})`;
  populateFiltersFromFiles(state.files.records || []);
}

function renderFilesTable(records) {
  const head = el('table-head');
  const body = el('records-body');
  head.innerHTML = `<tr>
    <th>Date</th><th>Model</th><th>Provider</th><th class="num">Prompt</th><th class="num">Completion</th><th class="num">Total</th><th class="num">Cost</th><th class="num">Requests</th><th>Source</th>
  </tr>`;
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
      <td class="num">${r.cost === null || r.cost === undefined || r.cost === '' ? '<span class="muted">unknown</span>' : fmtCost(r.cost, true)}</td>
      <td class="num">${fmt(r.requests)}</td>
      <td title="${escapeHtml(r.source || '')}">${escapeHtml((r.source || '').split(/[\\/]/).pop() || '-')}</td>
    </tr>`).join('') + (records.length > 500 ? `<tr><td colspan="9" class="empty">Showing first 500 rows. Use Export records (CSV) for the full filtered set.</td></tr>` : '');
}

function populateFiltersFromFiles(records) {
  const modelSel = el('model-filter');
  const providerSel = el('provider-filter');
  const curModel = modelSel.value;
  const models = Array.from(new Set(records.map(r => r.model || 'unknown'))).sort();
  modelSel.innerHTML = '<option value="all">All models</option>' + models.map(m => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join('');
  providerSel.innerHTML = '<option value="all">All providers</option>';
  providerSel.value = 'all';
  providerSel.disabled = true;
  if (models.includes(curModel)) modelSel.value = curModel;
}

/* ---------- Shared render ---------- */
function renderKpis(k) {
  el('kpi-total').textContent = fmt(k.total);
  el('kpi-total-note').textContent = k.totalNote;
  el('kpi-input').textContent = fmt(k.input);
  el('kpi-output').textContent = fmt(k.output);
  el('kpi-cache').textContent = fmt(k.cacheRead);
  el('kpi-cache-note').textContent = k.cacheNote;
  el('kpi-requests').textContent = fmt(k.requests);
  el('kpi-records').textContent = k.recordsLabel;
  el('kpi-cost').textContent = fmtCost(k.cost, k.hasPriceData);
  el('kpi-cost-note').textContent = k.hasPriceData ? 'from loaded data' : 'no price data';
}

function renderModelBars(models) {
  const wrap = el('model-bars');
  if (!models.length) { wrap.innerHTML = '<div class="empty">No model data.</div>'; return; }
  const max = Math.max(...models.map(m => Number(m.total_tokens) || 0), 1);
  wrap.innerHTML = models.slice(0, 10).map(m => {
    const val = Number(m.total_tokens) || 0;
    const pct = (val / max) * 100;
    return `<div class="bar-row">
      <div class="bar-name" title="${escapeHtml(m.label)}">${escapeHtml(m.label)}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div>
      <div class="bar-val">${fmt(val)}</div>
    </div>`;
  }).join('');
}

function renderTrend(days, { mode }) {
  const svg = el('trend-chart');
  const legend = el('trend-legend');
  const W = 760, H = 320, pad = {l: 58, r: 18, t: 16, b: 36};
  const innerW = W - pad.l - pad.r;
  const innerH = H - pad.t - pad.b;

  const series = mode === 'openbot'
    ? [
        { key: 'input_tokens', label: 'Input', color: '#7aaea3', cls: 'input' },
        { key: 'output_tokens', label: 'Output', color: '#d9a441', cls: 'output' },
        { key: 'cache_read_tokens', label: 'Cache read', color: '#4f8fb3', cls: 'cache' },
        { key: 'total_tokens', label: 'Total', color: '#1f7a6b', cls: 'total', width: 3 },
      ]
    : [
        { key: 'input_tokens', label: 'Prompt', color: '#7aaea3', cls: 'input' },
        { key: 'output_tokens', label: 'Completion', color: '#d9a441', cls: 'output' },
        { key: 'total_tokens', label: 'Total', color: '#1f7a6b', cls: 'total', width: 3 },
      ];

  legend.innerHTML = series.map(s => `<span><span class="dot ${s.cls}"></span>${s.label}</span>`).join('');

  if (!days.length) {
    svg.innerHTML = `<text x="${W/2}" y="${H/2}" text-anchor="middle" fill="#5d6c72" font-size="14">No trend data for the selected range</text>`;
    return;
  }
  const maxY = Math.max(...days.flatMap(d => series.map(s => Number(d[s.key]) || 0)), 1);
  const x = (i) => pad.l + (days.length === 1 ? innerW / 2 : (i * innerW / (days.length - 1)));
  const y = (v) => pad.t + innerH - ((Number(v) || 0) / maxY) * innerH;
  const line = (key) => days.map((d,i) => `${i===0?'M':'L'} ${x(i).toFixed(1)} ${y(d[key]).toFixed(1)}`).join(' ');

  let grid = '';
  for (let i = 0; i <= 4; i++) {
    const v = (maxY / 4) * i;
    const yy = y(v);
    grid += `<line x1="${pad.l}" y1="${yy}" x2="${W-pad.r}" y2="${yy}" stroke="#e6ecea" stroke-width="1"/>`;
    grid += `<text x="${pad.l-8}" y="${yy+4}" text-anchor="end" fill="#5d6c72" font-size="11">${compact(v)}</text>`;
  }
  const labelEvery = Math.ceil(days.length / 8);
  let labels = '';
  days.forEach((d,i) => {
    if (i % labelEvery !== 0 && i !== days.length - 1) return;
    const label = d.date === 'unknown' ? 'unknown' : d.date.slice(5);
    labels += `<text x="${x(i)}" y="${H-8}" text-anchor="middle" fill="#5d6c72" font-size="11">${escapeHtml(label)}</text>`;
  });

  const paths = series.map(s => `<path d="${line(s.key)}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2.2}" stroke-linecap="round" stroke-linejoin="round"/>`).join('');
  const points = days.map((d,i) => `<circle cx="${x(i)}" cy="${y(d.total_tokens)}" r="3" fill="#1f7a6b"><title>${escapeHtml(d.date)}: ${fmt(d.total_tokens)} total tokens</title></circle>`).join('');

  svg.innerHTML = `${grid}${paths}${points}${labels}`;
}

function renderEmpty() {
  renderKpis({ total:0,input:0,output:0,cacheRead:0,cacheWrite:0,requests:0,recordsLabel:'0 records',cost:null,hasPriceData:false,totalNote:'no data',cacheNote:'no data' });
  renderModelBars([]);
  renderTrend([], { mode: state.source === 'openbot' ? 'openbot' : 'files' });
  el('records-body').innerHTML = '<tr><td colspan="9" class="empty">No data loaded yet.</td></tr>';
  el('table-head').innerHTML = '';
}

function render() {
  if (state.source === 'openbot') renderOpenBot();
  else renderFiles();
}

/* ---------- Actions ---------- */
async function loadOpenBot() {
  setMessage('Loading OpenBot local stats...');
  try {
    const data = await api('/api/openbot-usage');
    data.fetched_at = new Date().toLocaleString();
    // keep all sessions for client-side filtering
    data.recent_sessions_all = data.sessions || data.recent_sessions || [];
    // If there are more sessions than recent_sessions, we still got summary from server; but we need all for filters.
    // Server returns recent_sessions limited; for full filtering, fetch full list via a second call is not available.
    // So we use the returned recent_sessions as the working set and also show totals from summary when no filters.
    state.openbot = data;
    // If API returned only recent subset, fall back to server summary by synthesizing when no filters.
    // Better: store all sessions returned. Our endpoint returns recent_sessions (limited) but summary over all sessions.
    // We'll render summary when no filters active; when filters active, filter on available sessions and note.
    render();
    const t = data.summary?.totals || {};
    const note = data.total_sessions > data.recent_sessions_all.length ? ` Showing ${data.recent_sessions_all.length} most recent sessions in table/filters; totals include all ${data.total_sessions} sessions.` : '';
    setMessage(`Loaded ${fmt(t.sessions)} OpenBot sessions (${fmt(t.total_tokens)} total tokens, cache read ${fmt(t.cache_read_tokens)}).${note}`, 'ok');
  } catch (e) {
    setMessage(e.message, 'error');
  }
}

async function loadFromPath() {
  const path = el('path-input').value.trim();
  if (!path) { setMessage('Enter a local file or folder path first.', 'error'); return; }
  setMessage('Loading from path...');
  try {
    const data = await api('/api/load-path', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({path}) });
    state.files = { records: data.records || [], source: data.source || '', truncated: !!data.truncated, total_records: data.total_records || (data.records||[]).length, loaded_at: new Date().toLocaleString() };
    render();
    setMessage(`Loaded ${fmt(data.total_records || 0)} records from ${state.files.source}.`, 'ok');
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
    state.files = { records: data.records || [], source: data.source || '', truncated: !!data.truncated, total_records: data.total_records || (data.records||[]).length, loaded_at: new Date().toLocaleString() };
    render();
    setMessage(`Loaded ${fmt(data.total_records || 0)} records from ${state.files.source}.`, 'ok');
  } catch (e) { setMessage(e.message, 'error'); }
}

function setSource(source) {
  state.source = source;
  el('source-openbot').classList.toggle('active', source === 'openbot');
  el('source-files').classList.toggle('active', source === 'files');
  el('openbot-source').style.display = source === 'openbot' ? '' : 'none';
  el('files-source').style.display = source === 'files' ? '' : 'none';
  el('provider-filter-wrap').style.display = source === 'openbot' ? '' : 'none';
  el('provider-filter').disabled = source !== 'openbot';
  render();
  if (source === 'openbot' && !state.openbot) loadOpenBot();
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
  if (state.source === 'openbot') {
    if (!state.openbot) { setMessage('Load OpenBot stats before exporting.', 'error'); return; }
    const filtered = getOpenBotSessionsFiltered();
    const summary = aggregateOpenBotSessions(filtered);
    download('openbot-token-summary.json', JSON.stringify({ source: state.openbot.source, filters: currentFilters(), summary, exported_at: new Date().toISOString() }, null, 2), 'application/json');
  } else {
    const filtered = getFilesFiltered();
    if (!filtered.length && !state.files.source) { setMessage('Load data before exporting.', 'error'); return; }
    download('token-summary.json', JSON.stringify({ source: state.files.source, filters: currentFilters(), summary: aggregateFiles(filtered) }, null, 2), 'application/json');
  }
}

function exportRecords() {
  if (state.source === 'openbot') {
    const rows = getOpenBotSessionsFiltered();
    if (!rows.length) { setMessage('No sessions to export.', 'error'); return; }
    const header = ['date','created_at','model_id','provider','agent','input_tokens','output_tokens','reasoning_tokens','cache_read_tokens','cache_write_tokens','total_tokens','cost','id'];
    const esc = (v) => { const s = v === null || v === undefined ? '' : String(v); return /[",\n]/.test(s) ? '"' + s.replace(/"/g,'""') + '"' : s; };
    const csv = [header.join(',')].concat(rows.map(r => header.map(k => esc(r[k])).join(','))).join('\n');
    download('openbot-sessions.csv', csv, 'text/csv');
  } else {
    const rows = getFilesFiltered();
    if (!rows.length) { setMessage('No records to export.', 'error'); return; }
    const header = ['date','model','provider','prompt_tokens','completion_tokens','total_tokens','cost','requests','source'];
    const esc = (v) => { const s = v === null || v === undefined ? '' : String(v); return /[",\n]/.test(s) ? '"' + s.replace(/"/g,'""') + '"' : s; };
    const csv = [header.join(',')].concat(rows.map(r => header.map(k => esc(r[k])).join(','))).join('\n');
    download('token-records.csv', csv, 'text/csv');
  }
}

function clearFilters() {
  el('model-filter').value = 'all';
  el('provider-filter').value = 'all';
  el('from-date').value = '';
  el('to-date').value = '';
  el('range-filter').value = '30';
  render();
}

async function refreshCurrent() {
  if (state.source === 'openbot') return loadOpenBot();
  if (state.files.source && state.files.source.startsWith('upload:')) { setMessage('Re-upload the file to refresh it, or load a local path.', 'error'); return; }
  if (el('path-input').value.trim()) return loadFromPath();
  setMessage('Load a path first, or switch to OpenBot source.', 'error');
}

async function init() {
  el('source-openbot').addEventListener('click', () => setSource('openbot'));
  el('source-files').addEventListener('click', () => setSource('files'));
  el('refresh-openbot').addEventListener('click', loadOpenBot);
  el('load-path-btn').addEventListener('click', () => { setSource('files'); loadFromPath(); });
  el('upload-btn').addEventListener('click', () => { setSource('files'); uploadFile(); });
  el('apply-filters').addEventListener('click', render);
  el('clear-filters').addEventListener('click', clearFilters);
  el('export-json').addEventListener('click', exportSummary);
  el('export-csv').addEventListener('click', exportRecords);
  el('refresh-current').addEventListener('click', refreshCurrent);
  el('path-input').addEventListener('keydown', (e) => { if (e.key === 'Enter') { setSource('files'); loadFromPath(); } });
  ['model-filter','provider-filter','from-date','to-date','range-filter'].forEach(id => el(id).addEventListener('change', render));

  try {
    const cfg = await api('/api/config');
    if (cfg.default_path) el('path-input').value = cfg.default_path;
    if (cfg.widget_release_url) el('download-widget').href = cfg.widget_release_url;
  } catch (e) { /* ignore */ }

  // default to OpenBot source
  setSource('openbot');
}
init();
