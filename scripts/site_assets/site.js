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
    const links = document.querySelectorAll(".language, .view-link");
    function preserveLocation() {
      for (const link of links) {
        const target = new URL(link.href);
        target.search = location.search;
        target.hash = location.hash;
        link.href = target.href;
      }
    }
    for (const link of document.querySelectorAll(".language")) {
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

    const summaryKey = "penguinharness-slides.summaries";
    const view = document.querySelector(".view-link");
    function saveSummaries(enabled) {
      try { localStorage.setItem(summaryKey, String(enabled)); } catch { /* Storage is optional. */ }
    }
    if (view) {
      view.setAttribute("role", "switch");
      view.setAttribute("aria-checked", String(view.dataset.active === "1"));
      view.addEventListener("click", () => {
        saveSummaries(view.dataset.active !== "1");
        // When scrolling without a permalink, keep the first visible slide in view.
        if (!location.hash && window.scrollY > 160) {
          const first = [...document.querySelectorAll(".slide")].find(slide =>
            slide.getBoundingClientRect().bottom > 145);
          if (first) view.hash = first.id;
        }
      });
      view.addEventListener("keydown", event => {
        if (event.key === " ") { event.preventDefault(); view.click(); }
      });
    }

    const toolbar = document.querySelector(".index-tools");
    if (toolbar) {
      const toggle = toolbar.querySelector(".toggle");
      const search = toolbar.querySelector("input");
      const entries = [...document.querySelectorAll("article")];
      const chapters = [...document.querySelectorAll(".framework details")];
      const targets = [...document.querySelectorAll("[data-notes]")];
      const compactLinks = targets.map(a => a.getAttribute("href"));
      let expandedBeforeSearch;
      function filter() {
        const term = search.value.trim().toLowerCase();
        const matches = node => node.textContent.toLowerCase().includes(term);
        if (term && !expandedBeforeSearch) expandedBeforeSearch = chapters.map(ch => ch.open);
        for (const entry of entries) {
          const all = matches(entry.querySelector(".entry"));
          for (const group of entry.querySelectorAll("details, .standalone")) {
            const heading = group.querySelector("summary");
            const showAll = all || (heading && matches(heading));
            for (const item of group.querySelectorAll("li")) item.hidden = !showAll && !matches(item);
            group.hidden = !group.querySelector("li:not([hidden])");
            if (term && heading) group.open = !group.hidden;
          }
          entry.hidden = !entry.querySelector("li:not([hidden])");
        }
        if (!term && expandedBeforeSearch) {
          chapters.forEach((ch, i) => { ch.open = expandedBeforeSearch[i]; });
          expandedBeforeSearch = null;
        }
        document.querySelector(".empty").hidden = entries.some(entry => !entry.hidden);
        const gallery = document.getElementById("gallery");
        if (gallery) gallery.hidden = Boolean(term);
      }
      function setSummaries(enabled) {
        toggle.setAttribute("aria-pressed", String(enabled));
        document.querySelector(".index").classList.toggle("summaries", enabled);
        targets.forEach((a, i) => { a.href = enabled ? a.dataset.notes : compactLinks[i]; });
        chapters.forEach(ch => { ch.open = enabled; });
        expandedBeforeSearch = null;
        filter();
      }
      function restore() {
        let saved;
        try { saved = localStorage.getItem(summaryKey); } catch { /* Default to compact. */ }
        if (toggle.getAttribute("aria-pressed") !== saved) setSummaries(saved === "true");
      }
      restore();
      toolbar.hidden = false;
      window.addEventListener("pageshow", event => { if (event.persisted) restore(); });
      toggle.addEventListener("click", () => {
        const enabled = toggle.getAttribute("aria-pressed") !== "true";
        setSummaries(enabled);
        saveSummaries(enabled);
      });
      search.addEventListener("input", () => {
        filter();
        if (window.scrollY > toolbar.offsetHeight) toolbar.parentNode.scrollIntoView();
      });
      document.querySelector(".rail").addEventListener("click", () => {
        search.value = "";
        filter();
      });
      document.addEventListener("keydown", event => {
        if (event.key === "/" && !event.ctrlKey && !event.metaKey && !event.altKey &&
            event.target !== search && !document.querySelector("dialog[open]")) {
          event.preventDefault();
          search.focus();
        }
      });
    }
    const dialog = document.querySelector("dialog");
    if (dialog?.showModal) {
      const previews = [...document.querySelectorAll(".preview")];
      let current;
      function show(index) {
        current = (index + previews.length) % previews.length;
        const preview = previews[current];
        const image = dialog.querySelector("img");
        image.src = preview.href;
        image.alt = preview.querySelector("img").alt;
        dialog.querySelector("output").textContent = (current + 1) + " / " + previews.length;
        dialog.querySelector("figure").replaceChildren(image, preview.nextElementSibling.cloneNode(true));
      }
      previews.forEach((preview, index) => {
        preview.addEventListener("click", event => {
          if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
          event.preventDefault();
          show(index);
          dialog.showModal();
        });
      });
      dialog.querySelector(".previous").addEventListener("click", () => show(current - 1));
      dialog.querySelector(".next").addEventListener("click", () => show(current + 1));
      dialog.addEventListener("keydown", event => {
        if (event.key === "ArrowLeft") show(current - 1);
        if (event.key === "ArrowRight") show(current + 1);
      });
      dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(); });
    }

    const sections = [...document.querySelectorAll('.rail a[href^="#"]')].map(link =>
      [link, document.getElementById(link.hash.slice(1))]);
    function trackSection() {
      const visible = sections.filter(([, node]) => node?.offsetHeight)
        .sort((a, b) => a[1].offsetTop - b[1].offsetTop);
      const current = visible.filter(([, node]) => node.getBoundingClientRect().top <= 160).pop() || visible[0];
      for (const [link] of sections) {
        if (link === current?.[0]) link.setAttribute("aria-current", "location");
        else link.removeAttribute("aria-current");
      }
    }
    trackSection();
    window.addEventListener("scroll", trackSection, { passive: true });

    const copySelector = "[data-copy], .copy-outline";
    for (const button of document.querySelectorAll(copySelector)) button.hidden = false;
    const notice = document.querySelector(".copy-notice");
    let noticeTimer;
    function announce(message) {
      clearTimeout(noticeTimer);
      notice.textContent = message;
      noticeTimer = setTimeout(() => { notice.textContent = ""; }, 2400);
    }
    function outlineText() {
      const lines = [];
      function collect(list, depth) {
        for (const item of list.children) {
          const row = item.firstElementChild;
          lines.push("  ".repeat(depth) + "- " + row.querySelector(".slide-title,.group-heading").textContent);
          if (item.classList.contains("group")) collect(item.lastElementChild, depth + 1);
        }
      }
      for (const list of document.querySelectorAll("#outline > ul")) collect(list, 0);
      return lines.join("\n");
    }
    document.addEventListener("click", async event => {
      const button = event.target.closest(copySelector);
      if (!button) return;
      const heading = document.getElementById(button.dataset.copy);
      const text = heading ? heading.textContent : outlineText();
      try {
        await navigator.clipboard.writeText(text);
      } catch {
        const field = document.createElement("textarea");
        field.value = text;
        field.className = "clipboard-field";
        document.body.append(field);
        field.select();
        let copied = false;
        try { copied = document.execCommand("copy"); } catch { /* Keep the selection available. */ }
        if (!copied) {
          if (heading) {
            field.remove();
            const range = document.createRange();
            range.selectNodeContents(heading);
            const selection = window.getSelection();
            selection.removeAllRanges();
            selection.addRange(range);
          } else {
            field.classList.add("manual-copy");
            field.addEventListener("blur", () => field.remove(), {once: true});
          }
          announce(chinese ? "已选中文字，请使用系统复制" : "Text selected. Use your device’s Copy command.");
          return;
        }
        field.remove();
        button.focus({preventScroll: true});
      }
      const kind = heading ? (chinese ? "标题" : "Title") : (chinese ? "大纲" : "Outline");
      announce(chinese ? "已复制" + kind : kind + " copied");
    });

    const jump = document.querySelector(".jump");
    if (jump) {
      const jumpForm = jump.closest("form");
      jumpForm.hidden = false;
      function revealTarget(focus = false) {
        const mark = document.getElementById(location.hash.slice(1));
        const slide = mark?.closest(".slide");
        jump.value = slide ? slide.id.slice(6) : "";
        if (focus && slide) {
          slide.scrollIntoView();
          slide.querySelector(".slide-link").focus({preventScroll: true});
        }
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
