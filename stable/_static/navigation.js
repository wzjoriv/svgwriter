// Page changes without reloading: a docs link fetches the next page and swaps the article, its footer and the
// right-hand contents in place, so the sidebar stays exactly as it is (only its highlight moves and the new
// page's section opens). Back and forward work; anything unexpected falls back to a normal page load.
(() => {
  if (!window.fetch || !window.history || !window.DOMParser) return;
  const root = new URL(document.documentElement.dataset.content_root || "./", location.href);
  const pages = new Map();

  const inDocs = (url) => url.origin === location.origin && url.pathname.startsWith(root.pathname)
    && /(\.html|\/)$/.test(url.pathname) && !url.pathname.includes("/_downloads/")
    && !url.pathname.includes("/_sources/") && !url.pathname.endsWith("/search.html");

  // Links and forms that stay on the page are written for the first page's folder: make them absolute.
  const fix = (scope) => {
    for (const link of scope.querySelectorAll("a[href]")) {
      if (link.getAttribute("href") === "#" && link.closest(".sidebar-tree")) link.href = location.pathname;
      else link.href = link.href;
    }
    for (const form of scope.querySelectorAll("form[action]")) form.action = form.action;
  };

  const load = (url) => {
    const key = url.pathname;
    if (!pages.has(key)) {
      pages.set(key, fetch(url.href, { credentials: "same-origin" }).then((response) => {
        if (!response.ok || !(response.headers.get("content-type") || "").includes("text/html")) throw new Error("not a page");
        return response.text();
      }).then((text) => new DOMParser().parseFromString(text, "text/html")));
      pages.get(key).catch(() => pages.delete(key));
    }
    return pages.get(key);
  };

  // The sidebar: highlight the new page and open its sections, leaving every other section as the reader left it.
  const mark = (url) => {
    const tree = document.querySelector(".sidebar-tree");
    if (!tree) return;
    for (const item of tree.querySelectorAll(".current, .current-page")) item.classList.remove("current", "current-page");
    for (const link of tree.querySelectorAll("a.current")) link.classList.remove("current");
    const link = [...tree.querySelectorAll("a[href]")].find((a) => new URL(a.href).pathname === url.pathname);
    if (!link) return;
    link.classList.add("current");
    const page = link.closest("li");
    if (page) page.classList.add("current-page");
    for (let item = page; item && tree.contains(item); item = item.parentElement.closest("li")) {
      item.classList.add("current");
      const box = item.querySelector(":scope > input.toctree-checkbox");
      if (box) box.checked = true;
    }
    const view = tree.closest(".sidebar-scroll");
    if (view) {
      const a = link.getBoundingClientRect();
      const v = view.getBoundingClientRect();
      if (a.top < v.top || a.bottom > v.bottom) view.scrollTo({ top: view.scrollTop + a.top - v.top - v.height / 2, behavior: "instant" });
    }
  };

  // The right-hand contents: highlight the section being read (the theme's own highlighter only knows the
  // first page).
  let spy = null;
  const watchSections = () => {
    if (spy) spy.disconnect();
    const links = [...document.querySelectorAll(".toc-tree a.reference[href^='#']")];
    const targets = links.map((a) => document.getElementById(decodeURIComponent(a.hash.slice(1)))).filter(Boolean);
    if (!targets.length || !("IntersectionObserver" in window)) return;
    const seen = new Map();
    spy = new IntersectionObserver((entries) => {
      for (const entry of entries) seen.set(entry.target, entry.isIntersecting);
      const first = targets.find((target) => seen.get(target)) || null;
      for (const a of links) {
        const on = first && a.hash.slice(1) === first.id;
        a.parentElement.classList.toggle("scroll-current", Boolean(on));
      }
    }, { rootMargin: "0px 0px -70% 0px" });
    for (const target of targets) spy.observe(target);
  };

  // What each page sets up on load, run again for the new content.
  const start = (scope) => {
    for (const old of scope.querySelectorAll("script")) {
      const script = document.createElement("script");
      for (const { name, value } of old.attributes) script.setAttribute(name, value);
      script.textContent = old.textContent;
      old.replaceWith(script);
    }
    try { if (typeof addCopyButtonToCodeCells === "function") addCopyButtonToCodeCells(); } catch (error) { /* buttons are optional */ }
    if (window.svgwriterReplay) window.svgwriterReplay(scope);
    if (window.MathJax && window.MathJax.typesetPromise) window.MathJax.typesetPromise([scope]);
    watchSections();
  };

  const swap = (next, url) => {
    const parts = [".content", ".toc-drawer"];
    const found = parts.map((selector) => [document.querySelector(selector), next.querySelector(selector)]);
    if (found.some(([here, there]) => !here || !there)) return false;
    document.title = next.title;
    document.documentElement.dataset.content_root = next.documentElement.dataset.content_root || "";
    for (const [here, there] of found) {
      const fresh = document.importNode(there, true);
      here.replaceWith(fresh);
      start(fresh);
    }
    mark(url);
    return true;
  };

  const scrollFor = (url, state) => {
    if (state && typeof state.y === "number") return window.scrollTo({ top: state.y, behavior: "instant" });
    const target = url.hash && document.getElementById(decodeURIComponent(url.hash.slice(1)));
    if (target) target.scrollIntoView({ behavior: "instant" });
    else window.scrollTo({ top: 0, behavior: "instant" });
  };

  const go = async (url, { push, state } = {}) => {
    try {
      const next = await load(url);
      if (push) {
        history.replaceState({ ...(history.state || {}), y: window.scrollY }, "");
        history.pushState({ y: null }, "", url.href);
      }
      if (!swap(next, url)) throw new Error("unexpected page");
      scrollFor(url, state);
      document.dispatchEvent(new CustomEvent("svgwriter:page", { detail: { url: url.href } }));
    } catch (error) {
      location.href = url.href;
    }
  };

  document.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    const link = event.target.closest("a[href]");
    if (!link || link.target || link.hasAttribute("download") || link.closest(".sidebar-versions")) return;
    const url = new URL(link.href, location.href);
    if (!inDocs(url)) return;
    if (url.pathname === location.pathname && url.hash) return;
    event.preventDefault();
    go(url, { push: true });
  });

  window.addEventListener("popstate", (event) => {
    const url = new URL(location.href);
    if (!inDocs(url)) return;
    go(url, { state: event.state });
  });

  const begin = () => {
    for (const part of document.querySelectorAll(".sidebar-drawer, .mobile-header, .announcement")) fix(part);
    history.replaceState({ ...(history.state || {}), y: null }, "");
    watchSections();
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", begin);
  else begin();
})();
