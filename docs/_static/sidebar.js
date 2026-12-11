// Open the Drawing guides in the sidebar on every page, so newcomers see the guide list without a click.
document.addEventListener("DOMContentLoaded", () => {
  for (const link of document.querySelectorAll(".sidebar-tree a.reference")) {
    if (!/sections\/drawing\.html$/.test(link.getAttribute("href") || "")) continue;
    const box = link.parentElement.querySelector(":scope > input.toctree-checkbox");
    if (box) box.checked = true;
  }
});
