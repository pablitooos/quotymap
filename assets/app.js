'use strict';
// Decorative motion is automatic and follows the device accessibility preference.
(() => {
  const root = document.documentElement;
  const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
  function update() {
    root.dataset.motion = preference.matches ? 'reduced' : 'full';
  }
  preference.addEventListener('change', update);
  root.toggleAttribute('data-motion-paused', document.hidden);
  update();
  document.addEventListener('visibilitychange', () => {
    root.toggleAttribute('data-motion-paused', document.hidden);
  });
})();

// Handle missing/blocked logo responses, including errors before this deferred script.
(() => {
  document.querySelectorAll('[data-logo-image]').forEach(image => {
    const showFallback = () => {
      image.hidden = true;
      const fallback = image.closest('.brand')?.querySelector('[data-brand-fallback]');
      if (fallback) fallback.hidden = false;
      document.querySelectorAll('[data-logo-warning]').forEach(warning => { warning.hidden = false; });
    };
    image.addEventListener('error', showFallback);
    if (image.complete && !image.naturalWidth) showFallback();
  });
})();

// Native project disclosures work without JS; remember the workspace across browser sessions.
(() => {
  const cards = Array.from(document.querySelectorAll('details.project-card'));
  if (!cards.length) return;
  const key = 'preventivi:open-projects:' + new URL('.', location.href).pathname;
  let stored = [];
  try {
    const value = JSON.parse(localStorage.getItem(key) || '[]');
    if (Array.isArray(value)) stored = value;
  } catch { /* Private browsing can deny storage. Native disclosures still work. */ }
  cards.forEach(card => {
    card.open = stored.includes(card.id);
    card.addEventListener('toggle', () => {
      try { localStorage.setItem(key, JSON.stringify(cards.filter(item => item.open).map(item => item.id))); }
      catch { /* Remembering the view is optional. */ }
    });
  });
  function openLinkedProject() {
    if (!/^#project-\d+$/.test(location.hash)) return;
    const card = document.getElementById(location.hash.slice(1));
    if (!cards.includes(card)) return;
    card.open = true;
    card.scrollIntoView({ block: 'start' });
  }
  openLinkedProject();
  window.addEventListener('hashchange', openLinkedProject);
})();

// Remember project search and status filters so returning to the list restores its context.
(() => {
  document.querySelectorAll('[data-list-toolbar]').forEach(toolbar => {
    const target = document.getElementById(toolbar.dataset.listTarget);
    const items = Array.from(target?.querySelectorAll('[data-list-item]') || []);
    if (!items.length) return;
    const input = toolbar.querySelector('[data-list-search]');
    const state = toolbar.querySelector('[data-list-filter]');
    const key = 'preventivi:list-filter:' + new URL('.', location.href).pathname + ':' + toolbar.dataset.listTarget;
    try {
      const saved = JSON.parse(localStorage.getItem(key) || '{}');
      if (typeof saved.search === 'string') input.value = saved.search;
      if (state && typeof saved.state === 'string' && Array.from(state.options).some(option => option.value === saved.state)) state.value = saved.state;
      const save = () => { try { localStorage.setItem(key, JSON.stringify({ search: input.value, state: state?.value || '' })); } catch { /* Filtering still works without saved preferences. */ } };
      input.addEventListener('input', save);
      state?.addEventListener('change', save);
      toolbar.addEventListener('reset', () => { try { localStorage.removeItem(key); } catch { /* Resetting filters still works. */ } });
    } catch { /* Search remains available when browser storage is disabled. */ }
  });
})();

// Compact mode reduces vertical space while keeping every project and task accessible.
(() => {
  const list = document.getElementById('projects-list');
  const button = document.querySelector('[data-project-density]');
  if (!list || !button) return;
  const key = 'preventivi:project-density:' + new URL('.', location.href).pathname;
  button.hidden = false;
  function setCompact(compact) {
    list.classList.toggle('is-compact', compact);
    button.setAttribute('aria-pressed', String(compact));
    button.textContent = compact ? 'Vista completa' : 'Vista compatta';
  }
  try { setCompact(localStorage.getItem(key) === 'compact'); }
  catch { setCompact(false); }
  button.addEventListener('click', () => {
    const compact = !list.classList.contains('is-compact');
    setCompact(compact);
    try { localStorage.setItem(key, compact ? 'compact' : 'full'); } catch { /* View preference is optional. */ }
  });
})();

// Keep the project ordering across browser sessions; PHP session storage remains the fallback.
(() => {
  const form = document.querySelector('form.project-sort');
  const select = form?.querySelector('select[name="sort"]');
  if (!form || !select) return;
  const key = 'preventivi:project-sort:' + new URL('.', location.href).pathname;
  const allowed = new Set(Array.from(select.options, option => option.value));
  const params = new URLSearchParams(location.search);
  try {
    if (params.has('sort')) {
      if (allowed.has(select.value)) localStorage.setItem(key, select.value);
    } else {
      const saved = localStorage.getItem(key);
      if (allowed.has(saved) && saved !== select.value) {
        select.value = saved;
        form.requestSubmit();
        return;
      }
    }
    select.addEventListener('change', () => {
      try { localStorage.setItem(key, select.value); } catch { /* PHP session keeps the choice for this session. */ }
      form.requestSubmit();
    });
    form.querySelector('[name="task_due"]')?.addEventListener('change', () => form.requestSubmit());
    const submitButton = form.querySelector('button[type="submit"]');
    if (submitButton) submitButton.hidden = true;
  } catch { /* Storage may be disabled; the existing form and PHP session still work. */ }
})();

// Filter the rendered lists locally; without JS every record remains available.
(() => {
  const normalize = value => value.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase('it').trim();
  document.querySelectorAll('[data-list-toolbar]').forEach(toolbar => {
    const target = document.getElementById(toolbar.dataset.listTarget);
    const items = Array.from(target?.querySelectorAll('[data-list-item]') || []);
    if (!items.length) return;
    const input = toolbar.querySelector('[data-list-search]');
    const state = toolbar.querySelector('[data-list-filter]');
    const count = toolbar.querySelector('[data-list-count]');
    const reset = toolbar.querySelector('[data-list-reset]');
    const empty = Array.from(document.querySelectorAll('[data-list-empty]'))
      .find(element => element.dataset.listEmpty === toolbar.dataset.listTarget);
    const entries = items.map(element => ({ element, text: normalize(element.dataset.listText || element.textContent) }));
    function filter() {
      const words = normalize(input.value).split(/\s+/).filter(Boolean);
      let visible = 0;
      entries.forEach(({ element, text }) => {
        const match = words.every(word => text.includes(word)) && (!state?.value || state.value === element.dataset.listState);
        element.hidden = !match;
        if (match) visible++;
      });
      count.textContent = visible + ' di ' + items.length + ' risultati';
      reset.hidden = !input.value && !state?.value;
      if (empty) empty.hidden = visible !== 0;
    }
    toolbar.hidden = false;
    toolbar.addEventListener('submit', event => event.preventDefault());
    input.addEventListener('input', filter);
    state?.addEventListener('change', filter);
    toolbar.addEventListener('reset', () => {
      input.value = '';
      if (state) state.value = '';
      filter();input.focus();
    });
    filter();
    // A direct project link (also after saving a task) must remain visible.
    function revealLinkedProject() {
      if (toolbar.dataset.listTarget !== 'projects-list' || !/^#project-\d+$/.test(location.hash)) return;
      const linked = document.getElementById(location.hash.slice(1));
      if (!items.includes(linked) || !linked.hidden) return;
      toolbar.reset();
      linked.open = true;
      linked.scrollIntoView({ block: 'start' });
    }
    revealLinkedProject();
    window.addEventListener('hashchange', revealLinkedProject);
  });
})();

(() => {
  const table = document.getElementById('quote-items');
  // Quantities: thousandths; prices: cents; VAT: hundredths of a percent.
  // Integer arithmetic keeps half-cent rounding identical to SQL/PHP.
  const scaled = (value, precision) => {
    const number = Number(String(value ?? '').replace(',', '.'));
    if (!Number.isFinite(number) || number < 0 || number > 9999999999) return 0n;
    return BigInt(number.toFixed(precision).replace('.', ''));
  };
  const roundDivide = (value, divisor) => (value + divisor / 2n) / divisor;
  const money = cents => (cents / 100n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.') + ',' +
    (cents % 100n).toString().padStart(2, '0') + ' €';
  function calculate() {
    if (!table) return;
    let subtotal = 0n;
    table.querySelectorAll('tbody tr').forEach(row => {
      const quantity = scaled(row.querySelector('[name="item_quantity[]"]')?.value, 3);
      const price = scaled(row.querySelector('[name="item_price[]"]')?.value, 2);
      const total = roundDivide(quantity * price, 1000n);
      subtotal += total;
      const output = row.querySelector('.line-total');
      if (output) output.textContent = money(total);
    });
    const taxRate = scaled(document.querySelector('[name="tax_rate"]')?.value, 2);
    const tax = roundDivide(subtotal * taxRate, 10000n);
    [['subtotal', subtotal], ['tax-total', tax], ['grand-total', subtotal + tax]].forEach(([id, value]) => {
      const output = document.getElementById(id);
      if (output) output.textContent = money(value);
    });
  }
  document.getElementById('add-item')?.addEventListener('click', event => {
    event.preventDefault();
    const body = table?.querySelector('tbody');
    if (!body) return;
    const row = document.createElement('tr');
    row.innerHTML = '<td><input name="item_description[]" list="quote-description-history" autocomplete="off" aria-label="Descrizione voce" required placeholder="Descrizione del servizio"></td><td><input name="item_quantity[]" aria-label="Quantità" type="number" min="0.001" step="0.001" value="1" required></td><td><input name="item_price[]" aria-label="Prezzo unitario in euro" type="number" min="0" step="0.01" value="0" required></td><td><button type="button" class="button danger remove-item" aria-label="Rimuovi voce">×</button></td>';
    body.appendChild(row);
    setupDescriptionInput(row.querySelector('[name="item_description[]"]'));
    row.querySelector('input').focus();
    calculate();
  });
  document.addEventListener('click', event => {
    const remove = event.target.closest('.remove-item');
    if (remove) {
      event.preventDefault();
      const row = remove.closest('tr');
      const body = row?.parentElement;
      if (body && body.children.length > 1) row.remove();
      else if (row) { row.querySelectorAll('input').forEach(input => { input.value = input.name === 'item_quantity[]' ? '1' : input.name === 'item_price[]' ? '0' : ''; }); }
      calculate();
    }
    if (event.target.closest('[data-print]')) { event.preventDefault(); window.print(); }
  });
  document.addEventListener('submit', event => {
    const form = event.target.closest('form[data-confirm]');
    if (form && !window.confirm(form.dataset.confirm || 'Confermi questa operazione?')) event.preventDefault();
  });
  table?.addEventListener('input', calculate);
  document.querySelector('[name="tax_rate"]')?.addEventListener('input', calculate);
  calculate();
  const projectQuotes = document.querySelector('[data-project-quotes]');
  const projectClient = projectQuotes?.form?.querySelector('[name="client_id"]');
  function filterProjectQuotes() {
    if (!projectQuotes || !projectClient) return;
    const client = projectClient.value;
    for (const option of projectQuotes.options) {
      const allowed = !option.value || (client !== '' && option.dataset.client === client);
      option.disabled = !allowed;
      option.hidden = !allowed;
    }
    if (projectQuotes.selectedOptions[0]?.disabled) projectQuotes.value = '';
    projectQuotes.disabled = client === '';
  }
  projectClient?.addEventListener('change', filterProjectQuotes);
  filterProjectQuotes();
  const historyList = document.getElementById('quote-description-history');
  if (table && historyList) {
    const descriptions = Array.from(historyList.options, option => option.value);
    const popup = document.createElement('div');
    popup.id = 'description-suggestions';
    popup.className = 'description-suggestions';
    popup.setAttribute('role', 'listbox');
    popup.setAttribute('aria-label', 'Descrizioni salvate');
    popup.hidden = true;
    document.body.appendChild(popup);
    let activeInput = null, matches = [], selected = -1;
    const normalize = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('it-IT');
    function closeSuggestions() {
      popup.hidden = true;
      if (activeInput) {
        activeInput.setAttribute('aria-expanded', 'false');
        activeInput.removeAttribute('aria-activedescendant');
      }
      selected = -1;
    }
    function positionSuggestions() {
      if (!activeInput || popup.hidden) return;
      const box = activeInput.getBoundingClientRect();
      if (box.bottom < 0 || box.top > innerHeight) { closeSuggestions(); return; }
      const width = Math.min(Math.max(box.width, 280), innerWidth - 24);
      popup.style.width = width + 'px';
      popup.style.left = Math.max(12, Math.min(box.left, innerWidth - width - 12)) + 'px';
      const below = innerHeight - box.bottom - 12;
      const above = box.top - 12;
      if (below < 150 && above > below) {
        popup.style.maxHeight = Math.min(224, above) + 'px';
        popup.style.top = 'auto';popup.style.bottom = (innerHeight - box.top + 4) + 'px';
      } else {
        popup.style.maxHeight = Math.max(64, Math.min(224, below)) + 'px';
        popup.style.top = (box.bottom + 4) + 'px';popup.style.bottom = 'auto';
      }
    }
    function selectDescription(index) {
      if (!activeInput || !matches[index]) return;
      activeInput.value = matches[index];
      activeInput.dispatchEvent(new Event('input', { bubbles: true }));
      closeSuggestions();activeInput.focus();
    }
    function showSuggestions(input) {
      if (activeInput !== input) closeSuggestions();
      activeInput = input;
      const query = normalize(input.value.trim());
      matches = descriptions.filter(value => normalize(value).includes(query)).slice(0, 10);
      popup.replaceChildren();selected = -1;
      if (!matches.length) { closeSuggestions(); return; }
      matches.forEach((description, index) => {
        const option = document.createElement('div');
        option.id = 'description-option-' + index;
        option.setAttribute('role', 'option');option.setAttribute('aria-selected', 'false');
        option.textContent = description;
        option.addEventListener('pointerdown', event => event.preventDefault());
        option.addEventListener('click', () => selectDescription(index));
        popup.appendChild(option);
      });
      popup.hidden = false;input.setAttribute('aria-expanded', 'true');
      input.removeAttribute('aria-activedescendant');positionSuggestions();
    }
    document.addEventListener('focusin', event => {
      if (event.target.matches('[name="item_description[]"]')) showSuggestions(event.target);
      else if (!popup.contains(event.target)) closeSuggestions();
    });
    table.addEventListener('input', event => {
      if (event.target.matches('[name="item_description[]"]')) showSuggestions(event.target);
    });
    table.addEventListener('keydown', event => {
      if (!event.target.matches('[name="item_description[]"]')) return;
      if (event.key === 'Escape') { closeSuggestions(); return; }
      if (event.key === 'Tab') { closeSuggestions(); return; }
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();if (popup.hidden) showSuggestions(event.target);
        if (popup.hidden) return;
        selected = selected < 0 ? (event.key === 'ArrowDown' ? 0 : matches.length - 1) : (selected + (event.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length;
        Array.from(popup.children).forEach((option, index) => option.setAttribute('aria-selected', String(index === selected)));
        event.target.setAttribute('aria-activedescendant', popup.children[selected].id);
        popup.children[selected].scrollIntoView({ block: 'nearest' });
      } else if (event.key === 'Enter' && !popup.hidden && selected >= 0) {
        event.preventDefault();selectDescription(selected);
      }
    });
    document.addEventListener('pointerdown', event => {
      if (event.target !== activeInput && !popup.contains(event.target)) closeSuggestions();
    });
    window.addEventListener('resize', positionSuggestions);
    document.addEventListener('scroll', positionSuggestions, true);
    table.querySelectorAll('[name="item_description[]"]').forEach(setupDescriptionInput);
  }
  function setupDescriptionInput(input) {
    if (!input) return;
    input.dataset.historyList = 'quote-description-history';
    input.removeAttribute('list');
    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-controls', 'description-suggestions');
    input.setAttribute('aria-expanded', 'false');
  }
})();

// Offline shell: the worker caches only static assets, never pages or business data.
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    const link = document.querySelector('link[rel="manifest"][data-sw]');
    if (link) navigator.serviceWorker.register(link.dataset.sw, { scope: './' }).catch(() => {});
  });
}

// Installation is user initiated. Connection notices never store business data.
(() => {
  const button = document.querySelector('[data-pwa-install]');
  const status = document.querySelector('[data-connection-status]');
  const standalone = window.matchMedia('(display-mode: standalone)');
  let prompt;
  let timer;
  function mode() {
    const installed = standalone.matches || navigator.standalone === true;
    document.documentElement.toggleAttribute('data-standalone', installed);
    if (button) button.hidden = installed || !prompt;
  }
  mode();
  standalone.addEventListener('change', mode);
  window.addEventListener('beforeinstallprompt', event => {
    // Preserve the browser's native install flow on pages without our button.
    if (!button) return;
    event.preventDefault();
    prompt = event;
    mode();
  });
  window.addEventListener('appinstalled', () => { prompt = null; mode(); });
  button?.addEventListener('click', async () => {
    if (!prompt) return;
    const current = prompt;
    prompt = null;
    button.hidden = true;
    try { await current.prompt(); await current.userChoice; }
    catch { /* The native browser menu remains available if installation fails. */ }
  });
  function connection(restored = false) {
    if (!status) return;
    clearTimeout(timer);
    status.hidden = navigator.onLine && !restored;
    status.classList.toggle('is-offline', !navigator.onLine);
    status.textContent = navigator.onLine
      ? 'Connessione ripristinata. Puoi riprendere il lavoro.'
      : 'Sei offline. I dati già aperti restano visibili. Riconnettiti prima di salvare o cambiare pagina.';
    if (navigator.onLine && restored) timer = setTimeout(() => { status.hidden = true; }, 5000);
  }
  connection();
  window.addEventListener('offline', () => connection());
  window.addEventListener('online', () => connection(true));
  window.addEventListener('pageshow', () => { mode(); connection(); });
})();

// Manual sync is a normal authenticated POST; prevent duplicate clicks while it runs.
(() => {
  const forms = document.querySelectorAll('[data-repository-sync]');
  forms.forEach(form => {
    form.addEventListener('submit', event => {
      if (form.dataset.submitting === '1') { event.preventDefault(); return; }
      form.dataset.submitting = '1';
      form.setAttribute('aria-busy', 'true');
      const button = form.querySelector('button[type="submit"]');
      button.disabled = true;
      button.textContent = 'Sincronizzazione…';
    });
  });
  window.addEventListener('pageshow', event => {
    if (!event.persisted) return;
    forms.forEach(form => {
      if (form.dataset.submitting !== '1') return;
      delete form.dataset.submitting;
      form.removeAttribute('aria-busy');
      const button = form.querySelector('button[type="submit"]');
      button.disabled = false;
      button.textContent = 'Sincronizza Git';
    });
  });
})();

// One request per Git connection keeps a long batch within the server request limits.
(() => {
  const form = document.querySelector('[data-sync-all]');
  const panel = document.querySelector('[data-bulk-sync]');
  if (!form || !panel || !window.fetch) return;
  const button = form.querySelector('button');
  const label = button.querySelector('span');
  const status = panel.querySelector('[data-bulk-sync-status]');
  const count = panel.querySelector('[data-bulk-sync-count]');
  const progress = panel.querySelector('progress');
  const results = panel.querySelector('[data-bulk-sync-results]');
  const refresh = panel.querySelector('[data-bulk-sync-refresh]');
  const forms = Array.from(document.querySelectorAll('[data-repository-sync]'));
  const eligible = forms.filter(item => !item.querySelector('button[type=submit]').disabled);
  const storageKey = 'preventivi:git-sync-result:' + new URL('.', location.href).pathname;
  let busy = false;
  form.hidden = false;
  button.disabled = eligible.length === 0;
  button.title = eligible.length ? `Aggiorna ${eligible.length} collegamenti attivi, anche quelli nascosti dai filtri` : 'Nessun collegamento Git attivo disponibile';

  function addResult(id, message, ok) {
    const item = document.createElement('li');
    item.className = ok ? 'sync-success' : 'sync-error';
    const link = document.createElement('a');
    link.href = '#project-' + id;
    link.textContent = document.getElementById('project-title-' + id)?.textContent || 'Progetto ' + id;
    link.addEventListener('click', () => {
      if (document.getElementById('project-' + id)?.hidden) {
        document.querySelector('[data-list-toolbar][data-list-target="projects-list"]')?.reset();
      }
    });
    const detail = document.createElement('span');
    detail.textContent = message;
    item.append(link, detail);
    results.append(item);
  }
  function summary(successes, failures, total) {
    count.textContent = `${successes + failures} / ${total}`;
    status.textContent = `${successes} Git sincronizzati` + (failures ? `, ${failures} con errori.` : '.');
  }

  // Only IDs and outcome flags cross the reload, then they are removed immediately.
  try {
    const saved = sessionStorage.getItem(storageKey);
    sessionStorage.removeItem(storageKey);
    const previous = saved ? JSON.parse(saved) : null;
    if (previous && Array.isArray(previous.items) && previous.items.length <= forms.length &&
        Number.isFinite(previous.at) && Date.now() - previous.at >= 0 && Date.now() - previous.at < 120000 &&
        previous.items.every(item => Number.isSafeInteger(item.id) && item.id > 0 && typeof item.ok === 'boolean')) {
      panel.hidden = false;
      progress.hidden = true;
      const successes = previous.items.filter(item => item.ok).length;
      summary(successes, previous.items.length - successes, previous.items.length);
      previous.items.forEach(item => {
        const error = document.getElementById('project-' + item.id)?.querySelector('.repository-error');
        addResult(item.id, item.ok ? 'Aggiornato' : error?.textContent || 'Sincronizzazione non riuscita. Apri il progetto per i dettagli.', item.ok);
      });
    }
  } catch { /* A blocked sessionStorage does not affect synchronization. */ }

  document.addEventListener('submit', event => {
    if (busy && event.target.matches('[data-repository-sync]')) {
      event.preventDefault();
      event.stopImmediatePropagation();
    }
  }, true);

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (busy || !eligible.length) return;
    busy = true;
    button.disabled = true;
    form.setAttribute('aria-busy', 'true');
    eligible.forEach(item => { item.querySelector('button[type=submit]').disabled = true; });
    panel.hidden = false;
    progress.hidden = false;
    refresh.hidden = true;
    results.replaceChildren();
    progress.max = eligible.length;
    progress.value = 0;
    const outcomes = [];
    let successes = 0;
    let failures = 0;
    let stopped = false;
    try {
      for (const [index, item] of eligible.entries()) {
        const id = Number(item.elements.namedItem('id').value);
        const name = document.getElementById('project-title-' + id)?.textContent || 'Progetto ' + id;
        label.textContent = `Sincronizzazione ${index + 1}/${eligible.length}…`;
        count.textContent = `${index} / ${eligible.length}`;
        status.textContent = `Aggiornamento di ${name}. Mantieni aperta questa pagina fino al termine.`;
        const controller = new AbortController();
        const timeout = window.setTimeout(() => controller.abort(), 65000);
        try {
          const response = await fetch(form.action, {
            method: 'POST', credentials: 'same-origin',
            headers: { 'Accept': 'application/json', 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
            body: new URLSearchParams({ csrf: form.elements.namedItem('csrf').value, id: String(id) }),
            signal: controller.signal
          });
          stopped = response.status === 401 || response.status === 403 || response.redirected;
          let data;
          try { data = await response.json(); }
          catch { stopped = true; throw new Error('Risposta non valida. Ricarica la pagina prima di riprovare.'); }
          if (!data || typeof data !== 'object' || Array.isArray(data)) {
            stopped = true;
            throw new Error('Risposta non valida. Ricarica la pagina prima di riprovare.');
          }
          if (!response.ok) throw new Error(typeof data.error === 'string' ? data.error : 'Sincronizzazione non riuscita.');
          const values = ['created', 'updated', 'missing', 'unchanged'];
          if (!data.counts || !values.every(key => Number.isSafeInteger(data.counts[key]) && data.counts[key] >= 0)) {
            stopped = true;
            throw new Error('Esito non valido. Ricarica la pagina per verificare i progetti.');
          }
          successes++;
          outcomes.push({ id, ok: true });
          addResult(id, `${data.counts.created} nuovi · ${data.counts.updated} aggiornati · ${data.counts.missing} assenti · ${data.counts.unchanged} invariati`, true);
        } catch (error) {
          if (error.name === 'AbortError' || error instanceof TypeError) stopped = true;
          failures++;
          outcomes.push({ id, ok: false });
          addResult(id, error.name === 'AbortError'
            ? 'Tempo di attesa superato. Verifica l’esito nel progetto prima di riprovare.'
            : error instanceof TypeError ? 'Connessione interrotta. Verifica l’esito nel progetto prima di riprovare.' : error.message, false);
        } finally { window.clearTimeout(timeout); }
        progress.value = index + 1;
        if (stopped) break;
      }
      summary(successes, failures, eligible.length);
      if (stopped) status.textContent += ' Procedura interrotta: ricarica la pagina per verificare la sessione e riprovare.';
      refresh.hidden = false;
      if (!stopped) {
        try {
          sessionStorage.setItem(storageKey, JSON.stringify({ at: Date.now(), items: outcomes }));
          location.reload();
        } catch { status.textContent += ' Premi “Visualizza progetti aggiornati” per aggiornare l’elenco.'; }
      }
    } finally {
      busy = false;
      button.disabled = false;
      label.textContent = 'Sincronizza tutti i Git';
      form.removeAttribute('aria-busy');
      eligible.forEach(item => { item.querySelector('button[type=submit]').disabled = false; });
    }
  });
})();

// Native details and radios keep path configuration usable without JavaScript.
(() => {
  document.querySelectorAll('[data-roadmap-path-picker]').forEach(picker => {
    const input = picker.querySelector('[name="roadmap_path"]');
    const panel = picker.querySelector('[data-roadmap-path-custom]');
    const summary = picker.querySelector('[data-roadmap-path-summary]');
    const update = () => {
      const custom = picker.querySelector('[name="roadmap_mode"]:checked').value === 'custom';
      input.disabled = !custom;
      input.required = custom;
      panel.hidden = !custom;
      summary.textContent = custom ? (input.value.trim() || 'Percorso personalizzato') : 'Automatico: docs/roadmap.md → ROADMAP.md';
    };
    picker.addEventListener('change', update);
    input.addEventListener('input', update);
    input.addEventListener('invalid', () => { picker.open = true; });
    update();
    window.addEventListener('pageshow', update);
  });
})();

// One in-memory catalog per page; credentials stay on the application server.
(() => {
  const controls = Array.from(document.querySelectorAll('[data-repository-picker]')).map(element => {
    const form = element.closest('form');
    return {
      element, form,
      details: element.closest('.repository-settings'),
      select: element.querySelector('[data-repository-select]'),
      filter: element.querySelector('[data-repository-filter]'),
      load: element.querySelector('[data-repository-load]'),
      more: element.querySelector('[data-repository-more]'),
      status: element.querySelector('[data-repository-status]'),
      manual: form.querySelector('[data-repository-manual]'),
      owner: form.elements.namedItem('owner'),
      repo: form.elements.namedItem('repo'),
      branch: form.elements.namedItem('branch'),
      initialKey: form.elements.namedItem('owner').value + '/' + form.elements.namedItem('repo').value,
      initialBranch: form.elements.namedItem('branch').value,
      automaticBranch: null
    };
  });
  if (!controls.length) return;
  const catalog = { entries: new Map(), started: false, loaded: false, busy: false, nextPage: 1, error: '' };
  const keyOf = entry => entry.owner + '/' + entry.repo;
  const normalize = value => value.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase('it');

  function render(control) {
    const current = control.owner.value.trim() && control.repo.value.trim()
      ? control.owner.value.trim() + '/' + control.repo.value.trim() : '';
    const term = normalize(control.filter.value.trim());
    const matches = Array.from(catalog.entries.values())
      .filter(entry => normalize(keyOf(entry)).includes(term))
      .sort((a, b) => keyOf(a).localeCompare(keyOf(b), 'it'));
    const placeholder = new Option('Scegli un repository', '');
    placeholder.disabled = true;
    control.select.replaceChildren(placeholder);
    if (current && !matches.some(entry => keyOf(entry) === current)) {
      control.select.add(new Option(current + ' (selezionato)', current));
    }
    matches.forEach(entry => control.select.add(new Option(keyOf(entry), keyOf(entry))));
    control.select.value = current;
    if (!current) control.select.value = '';
    control.select.disabled = catalog.busy || (!matches.length && !current);
    control.load.disabled = catalog.busy;
    control.load.textContent = catalog.started ? 'Aggiorna elenco' : 'Carica repository';
    control.more.hidden = !catalog.loaded || catalog.nextPage === null;
    control.more.disabled = catalog.busy;
    control.element.setAttribute('aria-busy', String(catalog.busy));
    control.status.classList.toggle('repository-error', Boolean(catalog.error));
    if (catalog.busy) control.status.textContent = 'Caricamento repository…';
    else if (catalog.error) control.status.textContent = catalog.error + ' Puoi riprovare o usare l’inserimento manuale.';
    else if (!catalog.started) control.status.textContent = 'Carica i repository del tuo account Gitea.';
    else if (!catalog.entries.size) control.status.textContent = 'Nessun repository disponibile per questo account.';
    else if (!matches.length) control.status.textContent = 'Nessuna corrispondenza tra i repository caricati.';
    else control.status.textContent = matches.length + ' repository' + (catalog.nextPage !== null ? ' · Puoi caricare altri risultati.' : '');
  }
  function renderAll() { controls.forEach(render); }

  async function load(control, reset = false) {
    if (catalog.busy) return;
    if (reset) {
      catalog.entries.clear();
      catalog.nextPage = 1;
      catalog.loaded = false;
    }
    if (catalog.nextPage === null) return;
    const page = catalog.nextPage;
    catalog.started = true;
    catalog.busy = true;
    catalog.error = '';
    renderAll();
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 30000);
    try {
      const response = await fetch(control.element.dataset.endpoint, {
        method: 'POST', credentials: 'same-origin', cache: 'no-store', redirect: 'error',
        headers: { 'Accept': 'application/json', 'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8' },
        body: new URLSearchParams({ csrf: control.form.elements.namedItem('csrf').value, repository_page: String(page) }),
        signal: controller.signal
      });
      let data;
      try { data = await response.json(); }
      catch (_) { throw new Error('Impossibile leggere l’elenco repository. Verifica la sessione e la connessione.'); }
      if (!response.ok) throw new Error(typeof data.error === 'string' ? data.error : 'Impossibile caricare i repository.');
      if (!Array.isArray(data.repositories) || !(data.next_page === null || (Number.isInteger(data.next_page) && data.next_page === page + 1))) {
        throw new Error('Elenco repository non valido.');
      }
      for (const entry of data.repositories) {
        if (!entry || typeof entry.owner !== 'string' || typeof entry.repo !== 'string' || typeof entry.default_branch !== 'string') {
          throw new Error('Elenco repository non valido.');
        }
      }
      data.repositories.forEach(entry => catalog.entries.set(keyOf(entry), entry));
      catalog.nextPage = data.next_page;
      catalog.loaded = true;
    } catch (error) {
      catalog.error = error.name === 'AbortError'
        ? 'Il caricamento dei repository ha impiegato troppo tempo.'
        : error instanceof TypeError ? 'Impossibile contattare il server. Verifica la connessione.' : error.message;
    } finally {
      window.clearTimeout(timeout);
      catalog.busy = false;
      renderAll();
    }
  }

  controls.forEach(control => {
    control.element.hidden = false;
    control.filter.addEventListener('input', () => render(control));
    control.load.addEventListener('click', () => load(control, true));
    control.more.addEventListener('click', () => load(control));
    control.details.addEventListener('toggle', () => {
      if (control.details.open && !catalog.started) load(control);
    });
    control.select.addEventListener('change', () => {
      const entry = catalog.entries.get(control.select.value);
      if (!entry) return;
      control.owner.value = entry.owner;
      control.repo.value = entry.repo;
      // Follow suggestions between choices while preserving any branch typed by the user.
      if (!control.branch.value.trim() || (control.automaticBranch !== null && control.branch.value === control.automaticBranch)) {
        control.branch.value = keyOf(entry) === control.initialKey ? control.initialBranch : entry.default_branch;
        control.automaticBranch = control.branch.value;
      }
      render(control);
    });
    control.branch.addEventListener('input', () => { control.automaticBranch = null; });
    control.owner.addEventListener('input', () => render(control));
    control.repo.addEventListener('input', () => render(control));
    control.form.addEventListener('invalid', event => {
      if (control.manual.contains(event.target)) control.manual.open = true;
    }, true);
    render(control);
    if (control.details.open && !catalog.started) load(control);
  });
})();

// Copy the bundled prompt; manual selection remains available without clipboard access.
(() => {
  const button = document.querySelector('[data-copy-roadmap]');
  const panel = document.querySelector('[data-roadmap-prompt]');
  const text = document.getElementById('roadmap-prompt-text');
  const status = document.querySelector('[data-roadmap-copy-status]');
  if (!button || !panel || !text || !status) return;
  button.hidden = false;
  button.addEventListener('click', async () => {
    button.disabled = true;
    status.textContent = '';
    try {
      await navigator.clipboard.writeText(text.value);
      status.textContent = 'Prompt copiato. Incollalo nella sessione Claude Code o Codex del progetto.';
    } catch {
      panel.open = true;
      text.focus();
      text.select();
      status.textContent = 'Copia automatica non disponibile. Il testo è selezionato: copialo dal menu del dispositivo o con Ctrl+C / Cmd+C.';
    } finally {
      button.disabled = false;
    }
  });
})();

// Only poll while visible; session failures stop polling and never cache deadline data.
(() => {
  const link = document.querySelector('[data-notification-count]');
  if (!link) return;
  let busy = false, stopped = false;
  const refresh = async () => {
    if (busy || stopped || document.hidden || !navigator.onLine) return;
    busy = true;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 10000);
    try {
      const response = await fetch(link.dataset.notificationEndpoint, {cache: 'no-store', signal: controller.signal, headers: {'Accept': 'application/json'}});
      if (response.status === 401) {
        stopped = true;
        link.setAttribute('aria-label', 'Notifiche · accedi');
        link.title = 'Notifiche · accedi';
        const badge = link.querySelector('[data-notification-badge]');
        if (badge) badge.hidden = true;
        return;
      }
      if (!response.ok) return;
      const data = await response.json();
      if (Number.isInteger(data.count) && data.count >= 0) {
        link.setAttribute('aria-label', `Notifiche (${data.count})`);
        const badge = link.querySelector('[data-notification-badge]');
        if (badge) { badge.textContent = String(data.count); badge.hidden = data.count === 0; }
      }
    } catch { /* Keep the last server-rendered count until the next successful refresh. */ }
    finally { clearTimeout(timeout); busy = false; }
  };
  setInterval(refresh, 60000);
  document.addEventListener('visibilitychange', refresh);
  window.addEventListener('online', refresh);
})();
