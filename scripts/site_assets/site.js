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

  const themeKey = "penguinharness-slides.theme";
  let theme = "system";
  try {
    const saved = localStorage.getItem(themeKey);
    if (saved === "light" || saved === "dark") theme = saved;
  } catch { /* System colors work without storage. */ }
  document.documentElement.dataset.theme = theme;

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
    const themeButton = document.querySelector(".theme");
    const chinese = document.documentElement.lang === "zh-CN";
    const names = chinese ? ["跟随系统", "浅色", "深色"] : ["System", "Light", "Dark"];
    const themes = ["system", "light", "dark"];
    function updateThemeControl() {
      const i = themes.indexOf(theme);
      const next = (i + 1) % themes.length;
      themeButton.title = chinese ? `当前外观：${names[i]}。切换到${names[next]}` : `${names[i]} appearance. Switch to ${names[next]}`;
      themeButton.setAttribute("aria-label", themeButton.title);
      themeButton.firstElementChild.textContent = ["◐", "☀", "☾"][i];
    }
    updateThemeControl();
    themeButton.hidden = false;
    themeButton.addEventListener("click", () => {
      theme = themes[(themes.indexOf(theme) + 1) % themes.length];
      document.documentElement.dataset.theme = theme;
      try { localStorage.setItem(themeKey, theme); } catch { /* Still apply for this visit. */ }
      updateThemeControl();
    });

    const jump = document.querySelector(".jump");
    if (jump) {
      for (const group of document.querySelectorAll(".group")) {
        const heading = group.querySelector(":scope > .group-heading");
        const list = group.querySelector(":scope > ul");
        const button = document.createElement("button");
        button.className = "group-toggle";
        button.type = "button";
        button.textContent = heading.textContent;
        button.setAttribute("aria-expanded", "true");
        button.setAttribute("aria-controls", list.id);
        button.addEventListener("click", () => {
          list.hidden = !list.hidden;
          button.setAttribute("aria-expanded", String(!list.hidden));
        });
        heading.replaceChildren(button);
      }
      const sectionLinks = [...document.querySelectorAll(".section-nav a")];
      const sections = sectionLinks.map(link => document.getElementById(link.hash.slice(1)));
      const toolbar = document.querySelector(".outline-bar");
      function highlightSection() {
        const readingLine = toolbar.getBoundingClientRect().bottom + 24;
        let current = sections[0];
        for (const section of sections) {
          if (section.getBoundingClientRect().top > readingLine) break;
          current = section;
        }
        for (const [i, link] of sectionLinks.entries()) {
          if (sections[i] === current) link.setAttribute("aria-current", "location");
          else link.removeAttribute("aria-current");
        }
      }
      const observer = new IntersectionObserver(highlightSection, {rootMargin: "-15% 0px -65%"});
      sections.forEach(section => observer.observe(section));
      for (const [i, link] of sectionLinks.entries()) {
        link.addEventListener("click", () => {
          const toggle = sections[i].querySelector(":scope > .group-heading button");
          if (toggle.getAttribute("aria-expanded") === "false") toggle.click();
        });
      }
      const jumpForm = jump.closest("form");
      jumpForm.hidden = false;
      function revealTarget(focus = false) {
        const target = document.getElementById(location.hash.slice(1));
        const isSlide = target?.classList.contains("slide");
        jump.value = isSlide ? target.id.slice(6) : "";
        if (!target || (!isSlide && !target.classList.contains("group"))) return;
        let wasHidden = false;
        for (let list = target.parentElement.closest("ul[hidden]"); list; list = list.parentElement.closest("ul[hidden]")) {
          list.hidden = false;
          list.parentElement.querySelector(":scope > .group-heading button").setAttribute("aria-expanded", "true");
          wasHidden = true;
        }
        if (wasHidden || focus) target.scrollIntoView();
        if (focus) target.querySelector("a, button").focus({preventScroll: true});
      }
      jump.addEventListener("focus", () => jump.select());
      jumpForm.addEventListener("submit", event => {
        event.preventDefault();
        location.hash = "slide-" + jump.valueAsNumber;
        revealTarget(true);
      });
      revealTarget();
      window.addEventListener("hashchange", () => revealTarget());
    }
    preserveLocation();
    window.addEventListener("hashchange", preserveLocation);
  });
})();
