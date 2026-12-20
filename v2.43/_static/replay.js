// Animated SVG figures: start their animations when they scroll into view, and a replay button (↻) restarts
// them. With prefers-reduced-motion, inline pictures stay paused until the reader presses replay.
(() => {
  const ANIMATED = /<(animate|animateTransform|animateMotion|animateColor|set)\b/;
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cache = new Map();

  const isAnimated = async (url) => {
    if (!url || !/\.svg(\?|#|$)/.test(url)) return false;
    if (!cache.has(url)) {
      cache.set(url, fetch(url).then((r) => (r.ok ? r.text() : "")).then((t) => ANIMATED.test(t)).catch(() => false));
    }
    return cache.get(url);
  };

  // Restart one figure: inline SVGs rewind their clock; images and objects reload their file.
  const restart = (el) => {
    if (el instanceof SVGSVGElement) {
      el.setCurrentTime(0);
      el.unpauseAnimations();
    } else if (el.tagName === "OBJECT") {
      const doc = el.contentDocument && el.contentDocument.documentElement;
      if (doc && doc.setCurrentTime) { doc.setCurrentTime(0); doc.unpauseAnimations(); }
      else el.data = el.data;
    } else {
      const src = el.getAttribute("src");
      el.setAttribute("src", src.replace(/\?replay=\d*$/, "") + "?replay=" + Date.now());
    }
  };

  const addButton = (el) => {
    let host = el.parentElement;
    if (host && host.tagName === "A") host = host.parentElement;
    if (!host || host.querySelector(":scope > .replay-button")) return;
    host.classList.add("replay-host");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "replay-button";
    button.title = "Replay the animation";
    button.setAttribute("aria-label", "Replay the animation");
    button.textContent = "↻";
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      restart(el);
    });
    host.appendChild(button);
  };

  const observer = "IntersectionObserver" in window && !reduced
    ? new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        observer.unobserve(entry.target);
        restart(entry.target);
      }
    }, { threshold: 0.3 })
    : null;

  const setUp = (el) => {
    addButton(el);
    if (el instanceof SVGSVGElement) {
      el.pauseAnimations();
      el.setCurrentTime(0);
      if (observer) observer.observe(el);
    } else if (observer) {
      observer.observe(el);
    }
  };

  document.addEventListener("DOMContentLoaded", async () => {
    const article = document.querySelector("article") || document.body;
    for (const svg of article.querySelectorAll("svg")) {
      if (svg.parentElement.closest("svg")) continue;
      if (svg.querySelector("animate, animateTransform, animateMotion, animateColor, set")) setUp(svg);
    }
    for (const el of article.querySelectorAll("img, object")) {
      if (el.parentElement.tagName === "OBJECT") continue;
      const url = el.tagName === "OBJECT" ? el.getAttribute("data") : el.getAttribute("src");
      if (await isAnimated(url)) setUp(el);
    }
  });
})();
