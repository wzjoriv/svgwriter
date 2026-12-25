// Script of the live preview page (page.html). No places are filled in here.
//
// It reads the first state from <script id='vecscript-state'>. The state lists the views (the tabs): each has
// a name, its drawing (svg), and optionally the controls it declares itself (form, readouts, error).
// The script
//   - shows the controls of the selected tab only, and swaps them when another tab is selected,
//   - posts a tab's control values to /values?view=<name> when one changes, and shows the tab's new drawing,
//   - posts to /build when Export is clicked,
//   - polls /version and refetches /state when the project changed on disk (or, while the state says loading,
//     when the project has been drawn for the first time),
//   - keeps aria-busy on the canvas true while the drawing shown is not the latest one: the project is loading,
//     a control moved and its drawing has not come back yet.
// Element ids starting with vecscript- are set in page.html.
// Comment lines and indentation are removed when the file is loaded, so write it for people.
// Every statement ends with a semicolon, and no comment shares a line with code.

(() => {

  // ---- Elements and state ----

  const $ = i => document.getElementById('vecscript-' + i);
  const panel = $('panel');
  const canvas = $('canvas');
  const tabs = $('tabs');
  const status = $('status');
  const problem = $('error');
  const build = $('build');

  // state: the latest answer of the server (views, error, version, ...)
  // tab: index of the shown view
  // urls: view name -> object URL of its drawing
  // groups: view name -> {form: the form's HTML, node: its element in the panel}
  // flights: view name -> {sent, applied, ctl}: numbers of the last request sent and the last answer shown,
  //   and the controller that aborts the request in flight
  // changed: names of the views whose controls moved since the last request
  // timer: the debounce timer, 0 when none is waiting
  // pending: requests for values sent and not answered (nor aborted) yet
  let state = JSON.parse($('state').textContent);
  let tab = 0;
  let timer = 0;
  let pending = 0;
  const urls = new Map();
  const groups = new Map();
  const flights = new Map();
  const changed = new Set();


  // ---- Messages ----

  const say = t => {
    status.textContent = t;
  };

  // Whether the canvas shows the latest drawing, for assistive technology and anything else watching the page
  const busy = () => {
    canvas.setAttribute('aria-busy', String(state.loading === true || timer !== 0 || pending > 0));
  };

  const fail = t => {
    problem.textContent = t || '';
    problem.hidden = !t;
  };

  // The error to show: the shown view's own, else the project's
  const currentError = () => {
    const v = state.views[tab];
    return v && v.error !== undefined ? v.error : state.error;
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

  // All values of one view's controls, by field name
  const values = name => {
    const v = {};
    groups.get(name).node.querySelectorAll('.field').forEach(f => {
      v[f.dataset.name] = read(f);
    });
    return v;
  };


  // ---- The controls panel: one group per view, only the shown view's group visible ----

  // Make a group for each view that has a form, and rewrite the ones whose form changed
  const buildGroups = () => {
    const names = new Set(state.views.map(v => v.name));
    for (const [name, g] of groups) {
      if (!names.has(name)) {
        g.node.remove();
        groups.delete(name);
      }
    }
    for (const v of state.views) {
      if (v.form === undefined) continue;
      let g = groups.get(v.name);
      if (g && g.form === v.form) continue;
      if (!g) {
        g = {node: document.createElement('div')};
        g.node.className = 'view-controls';
        g.node.dataset.view = v.name;
        panel.append(g.node);
        groups.set(v.name, g);
      }
      g.form = v.form;
      g.node.innerHTML = v.form;
    }
  };

  // Show the shown view's group; the panel hides when that view has no controls
  const showGroup = () => {
    const v = state.views[tab];
    for (const [name, g] of groups) g.node.hidden = !v || name !== v.name;
    const g = v && groups.get(v.name);
    panel.hidden = !(g && g.form);
  };

  // Write the readout texts the views carry
  const writeReadouts = views => {
    for (const v of views) {
      const g = groups.get(v.name);
      if (!g) continue;
      for (const [n, t] of Object.entries(v.readouts || {})) {
        const o = g.node.querySelector(`.field[data-name="${CSS.escape(n)}"] output`);
        if (o) o.textContent = t;
      }
    }
  };


  // ---- Showing the drawing ----

  // Mark the selected tab, show its controls and its drawing (or nothing when there is none)
  const show = () => {
    const v = state.views[tab];
    [...tabs.children].forEach((b, i) => {
      b.setAttribute('aria-selected', String(i === tab));
      b.tabIndex = i === tab ? 0 : -1;
      if (i === tab) b.scrollIntoView({inline: 'nearest', block: 'nearest'});
    });
    showGroup();
    fail(currentError());
    if (!v) {
      canvas.replaceChildren();
      return;
    }
    let img = canvas.querySelector('img');
    if (!img) {
      img = document.createElement('img');
      canvas.append(img);
    }
    img.src = urls.get(v.name);
    img.alt = v.name;
  };

  const pick = i => {
    tab = i;
    show();
    tabs.children[i]?.focus();
  };

  // Take a new state. A partial one lists only the views that changed; the others stay as they were.
  const apply = d => {
    const partial = d.partial === true;
    const views = partial ? state.views.map(v => ({...v, ...d.views.find(n => n.name === v.name)})) : d.views;
    state = {...state, ...d, views};
    const names = new Set(views.map(v => v.name));
    for (const [name, u] of urls) {
      if (!names.has(name)) {
        URL.revokeObjectURL(u);
        urls.delete(name);
      }
    }
    for (const v of d.views) {
      if (urls.has(v.name)) URL.revokeObjectURL(urls.get(v.name));
      urls.set(v.name, URL.createObjectURL(new Blob([v.svg], {type: 'image/svg+xml'})));
    }
    tab = Math.min(tab, Math.max(views.length - 1, 0));
    if (!partial) {
      tabs.replaceChildren(...(views.length > 1 ? views.map((v, i) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.setAttribute('role', 'tab');
        b.textContent = v.name;
        b.onclick = () => pick(i);
        return b;
      }) : []));
      buildGroups();
    }
    writeReadouts(d.views);
    show();
    busy();
    if (state.loading === true) say('Loading the project…');
    else say(currentError() ? 'Drawing failed; showing the last drawing that worked' : `Rendered in ${state.ms} ms`);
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

  // Post one view's values; an older answer arriving after a newer one is dropped
  const send = name => {
    if (!flights.has(name)) flights.set(name, {sent: 0, applied: 0, ctl: null});
    const f = flights.get(name);
    const my = ++f.sent;
    if (f.ctl) f.ctl.abort();
    f.ctl = new AbortController();
    const t0 = performance.now();
    pending += 1;
    busy();
    say('Rendering…');
    fetch('/values?view=' + encodeURIComponent(name), {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(values(name)),
      signal: f.ctl.signal,
    })
      .then(r => r.json())
      .then(d => {
        if (my <= f.applied) return;
        f.applied = my;
        if (d.views === undefined) {
          fail(d.error);
          say('Value not accepted');
          return;
        }
        apply(d);
        if (!currentError()) say(`Rendered in ${d.ms} ms · ${Math.round(performance.now() - t0)} ms round trip`);
      })
      .catch(e => {
        if (e.name !== 'AbortError') say('The preview server is not answering');
      })
      .finally(() => {
        pending -= 1;
        busy();
      });
  };

  // Wait for a pause in the changes before sending; each view that changed sends its own values
  const later = e => {
    const g = e.target.closest('.view-controls');
    if (g) changed.add(g.dataset.view);
    clearTimeout(timer);
    timer = setTimeout(() => {
      timer = 0;
      const names = [...changed];
      changed.clear();
      names.forEach(send);
      busy();
    }, state.debounce);
    busy();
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
        fail(currentError());
        say(`Wrote ${d.files.length} files in ${(d.ms / 1000).toFixed(1)} s: ${d.files.join(', ')}`);
      })
      .catch(() => say('The preview server is not answering'))
      .finally(() => {
        build.disabled = false;
      });
  });


  // ---- Following changes on disk ----

  // Poll the version; when it differs, fetch the new state (with the controls of every view)
  setInterval(() => fetch('/version')
    .then(r => r.text())
    .then(v => {
      if (Number(v) === state.version) return;
      return fetch('/state')
        .then(r => r.json())
        .then(d => {
          if (d.follow) tab = d.views.length - 1;
          apply(d);
        });
    })
    .catch(() => {}), state.poll);


  // ---- Start ----

  if (state.follow) tab = state.views.length - 1;
  apply(state);

})();
