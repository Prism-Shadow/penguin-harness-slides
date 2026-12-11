(() => {
  const preferenceKey = "penguinharness-slides.language";
  function preferredLanguage() {
    try {
      const saved = localStorage.getItem(preferenceKey);
      if (saved === "zh" || saved === "en") return saved;
    } catch { /* The reader may have disabled storage. */ }
    for (const name of navigator.languages || [navigator.language]) {
      const language = name.toLowerCase().split("-")[0];
      if (language === "zh" || language === "en") return language;
    }
    return "en";
  }

  // Only the unprefixed URLs negotiate a language; explicit shared links keep theirs.
  if (document.documentElement.dataset.languageRoute === "auto") {
    const locale = preferredLanguage() === "zh" ? "zh-CN" : "en";
    const target = new URL(document.querySelector(`link[hreflang="${locale}"]`).href);
    target.search = location.search;
    target.hash = location.hash;
    location.replace(target.href);
    return;
  }

  document.addEventListener("DOMContentLoaded", () => {
    const links = document.querySelectorAll(".language");
    function preserveLocation() {
      for (const link of links) {
        const target = new URL(link.href);
        target.search = location.search;
        target.hash = location.hash;
        link.href = target.href;
      }
    }
    for (const link of links) {
      link.addEventListener("click", () => {
        try {
          localStorage.setItem(preferenceKey, link.hreflang === "zh-CN" ? "zh" : "en");
        } catch { /* The language link also works without storage. */ }
      });
    }
    preserveLocation();
    window.addEventListener("hashchange", preserveLocation);
  });
})();
