// Script of the live preview page (page.html). No places are filled in here.
//
// It reads the first state from <script id='svgwriter-state'>, then
//   - posts the controls' values to /values when one changes, and shows the new drawing,
//   - posts to /build when Export is clicked,
//   - polls /version and refetches /state when the project changed on disk.
// Element ids starting with svgwriter- are set in page.html.
// Comment lines and indentation are removed when the file is loaded, so write it for people.
// Every statement ends with a semicolon, and no comment shares a line with code.

(() => {

  // ---- Elements and state ----

  const $ = i => document.getElementById('svgwriter-' + i);
  const panel = $('panel');
  const canvas = $('canvas');
  const tabs = $('tabs');
  const status = $('status');
  const problem = $('error');
  const build = $('build');

  // state: the latest answer of the server (views, readouts, error, form, version, ...)
  // tab: index of the shown view; urls: one object URL per view
  // sent / applied: numbers of the last request sent and of the last answer shown
  // ctl: aborts the request in flight; timer: the debounce timer
  let state = JSON.parse($('state').textContent);
  let form = state.form;
  let tab = 0;
  let urls = [];
  let sent = 0;
  let applied = 0;
  let ctl = null;
  let timer = 0;


  // ---- Messages ----

  const say = t => {
    status.textContent = t;
  };

  const fail = t => {
    problem.textContent = t || '';
    problem.hidden = !t;
  };


  // ---- Reading the controls ----

  // The value of one field, by the kind the form gave it (data-kind)
  const read = f => {
    const k = f.dataset.kind;
    const inputs = [...f.querySelectorAll('input,select')];
    if (k === 'number') return Number(inputs[0].value);
    if (k === 'pair') return inputs.map(i => Number(i.value)).sort((a, b) => a - b);
    if (k === 'bool') return inputs[0].checked;
    if (k === 'text') return inputs[0].value;
    const s = f.querySelector('select');
    if (k === 'indices') return [...s.selectedOptions].map(o => Number(o.value));
    return Number(s ? s.value : f.querySelector('input:checked').value);
  };

  // All values, by field name
  const values = () => {
    const v = {};
    panel.querySelectorAll('.field').forEach(f => {
      v[f.dataset.name] = read(f);
    });
    return v;
  };


  // ---- Showing the drawing ----

  // Mark the selected tab and show its drawing (or nothing when there is none)
  const show = () => {
    const v = state.views[tab];
    [...tabs.children].forEach((b, i) => {
      b.setAttribute('aria-selected', String(i === tab));
      b.tabIndex = i === tab ? 0 : -1;
      if (i === tab) b.scrollIntoView({inline: 'nearest', block: 'nearest'});
    });
    if (!v) {
      canvas.replaceChildren();
      return;
    }
    let img = canvas.querySelector('img');
    if (!img) {
      img = document.createElement('img');
      canvas.append(img);
    }
    img.src = urls[tab];
    img.alt = v.name;
  };

  const pick = i => {
    tab = i;
    show();
    tabs.children[i]?.focus();
  };

  // Take a new state: rebuild the object URLs and tabs, update readouts, error and status
  const apply = d => {
    state = {...state, ...d};
    urls.forEach(u => URL.revokeObjectURL(u));
    urls = state.views.map(v => URL.createObjectURL(new Blob([v.svg], {type: 'image/svg+xml'})));
    tab = Math.min(tab, Math.max(state.views.length - 1, 0));
    tabs.replaceChildren(...(state.views.length > 1 ? state.views.map((v, i) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.setAttribute('role', 'tab');
      b.textContent = v.name;
      b.onclick = () => pick(i);
      return b;
    }) : []));
    for (const [n, t] of Object.entries(state.readouts || {})) {
      const o = panel.querySelector(`.field[data-name="${CSS.escape(n)}"] output`);
      if (o) o.textContent = t;
    }
    fail(state.error);
    show();
    say(state.error ? 'Drawing failed; showing the last drawing that worked' : `Rendered in ${state.ms} ms`);
  };

  // Left and right arrows move between tabs
  tabs.addEventListener('keydown', e => {
    const n = state.views.length;
    const step = {ArrowRight: 1, ArrowLeft: -1}[e.key];
    if (step && n) {
      e.preventDefault();
      pick((tab + step + n) % n);
    }
  });


  // ---- Sending the controls' values ----

  // Post the values; an older answer arriving after a newer one is dropped
  const send = () => {
    const my = ++sent;
    if (ctl) ctl.abort();
    ctl = new AbortController();
    const t0 = performance.now();
    say('Rendering…');
    fetch('/values', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(values()),
      signal: ctl.signal,
    })
      .then(r => r.json())
      .then(d => {
        if (my <= applied) return;
        applied = my;
        if (d.views === undefined) {
          fail(d.error);
          say('Value not accepted');
          return;
        }
        apply(d);
        if (!d.error) say(`Rendered in ${d.ms} ms · ${Math.round(performance.now() - t0)} ms round trip`);
      })
      .catch(e => {
        if (e.name !== 'AbortError') say('The preview server is not answering');
      });
  };

  // Wait for a pause in the changes before sending
  const later = () => {
    clearTimeout(timer);
    timer = setTimeout(send, state.debounce);
  };

  panel.addEventListener('input', later);
  panel.addEventListener('change', later);
  panel.addEventListener('submit', e => e.preventDefault());


  // ---- Export button ----

  build.addEventListener('click', () => {
    build.disabled = true;
    say('Building outputs…');
    fetch('/build', {method: 'POST'})
      .then(r => r.json())
      .then(d => {
        if (d.error) {
          fail(d.error);
          say('Build failed');
          return;
        }
        fail(state.error);
        say(`Wrote ${d.files.length} files in ${(d.ms / 1000).toFixed(1)} s: ${d.files.join(', ')}`);
      })
      .catch(() => say('The preview server is not answering'))
      .finally(() => {
        build.disabled = false;
      });
  });


  // ---- Following changes on disk ----

  // Poll the version; when it differs, fetch the new state (and the new controls if they changed)
  setInterval(() => fetch('/version')
    .then(r => r.text())
    .then(v => {
      if (Number(v) === state.version) return;
      return fetch('/state')
        .then(r => r.json())
        .then(d => {
          if (d.follow) tab = d.views.length - 1;
          if (d.form !== form) {
            form = d.form;
            panel.innerHTML = form;
            panel.hidden = !form;
          }
          apply(d);
        });
    })
    .catch(() => {}), state.poll);


  // ---- Start ----

  if (state.follow) tab = state.views.length - 1;
  apply(state);

})();
