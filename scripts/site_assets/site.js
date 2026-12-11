function syncFragment() {
  const fragment = window.location.hash;
  for (const link of document.querySelectorAll(".language")) {
    const url = new URL(link.href);
    url.hash = fragment;
    link.href = url.href;
  }
  const target = document.getElementById(fragment.slice(1));
  if (!target) return;
  let changed = false;
  for (let group = target.closest("details"); group; group = group.parentElement.closest("details")) {
    if (!group.open) {
      group.open = true;
      changed = true;
    }
  }
  if (changed) target.scrollIntoView();
}
window.addEventListener("hashchange", syncFragment);
syncFragment();
