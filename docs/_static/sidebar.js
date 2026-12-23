// Remembers how far the left sidebar is scrolled, so the next page opens with the sidebar where it was
// (restored before the page is drawn, in the theme's sidebar/scroll-end.html), and lets the browser fetch
// a docs page while the pointer rests on its link.
(() => {
  if (HTMLScriptElement.supports && HTMLScriptElement.supports("speculationrules")) {
    const site = new URL(document.documentElement.dataset.content_root || "./", location.href).pathname;
    const rules = document.createElement("script");
    rules.type = "speculationrules";
    rules.textContent = JSON.stringify({
      prefetch: [{ where: { and: [{ href_matches: `${site}*` }, { not: { href_matches: `${site}_downloads/*` } }] },
                   eagerness: "moderate" }],
    });
    document.head.appendChild(rules);
  }

  function watch() {
    const scroller = document.querySelector(".sidebar-scroll");
    if (!scroller) return;
    const save = () => sessionStorage.setItem("svgwriter-sidebar-scroll", String(scroller.scrollTop));
    scroller.addEventListener("scroll", save, { passive: true });
    window.addEventListener("pagehide", save);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", watch);
  } else {
    watch();
  }
})();
