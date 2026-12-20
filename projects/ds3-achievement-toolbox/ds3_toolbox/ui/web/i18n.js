/* DS3 Achievement Toolbox — frontend i18n helper */
(function (global) {
  "use strict";

  const state = {
    locale: "en",
    preference: "system",
    htmlLang: "en",
    strings: {},
  };

  function format(text, vars) {
    if (!vars) return text;
    return String(text).replace(/\{(\w+)\}/g, (_, key) =>
      vars[key] === undefined || vars[key] === null ? `{${key}}` : String(vars[key])
    );
  }

  function t(key, vars) {
    const text = state.strings[key];
    if (text === undefined || text === null || text === "") return key;
    return format(text, vars);
  }

  function applyStatic(root) {
    const scope = root || document;
    scope.querySelectorAll("[data-i18n]").forEach((el) => {
      el.textContent = t(el.getAttribute("data-i18n"));
    });
    scope.querySelectorAll("[data-i18n-html]").forEach((el) => {
      el.innerHTML = t(el.getAttribute("data-i18n-html"));
    });
    scope.querySelectorAll("[data-i18n-title]").forEach((el) => {
      el.setAttribute("title", t(el.getAttribute("data-i18n-title")));
    });
    scope.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      el.setAttribute("placeholder", t(el.getAttribute("data-i18n-placeholder")));
    });
    scope.querySelectorAll("[data-i18n-aria]").forEach((el) => {
      el.setAttribute("aria-label", t(el.getAttribute("data-i18n-aria")));
    });
    scope.querySelectorAll("[data-i18n-alt]").forEach((el) => {
      el.setAttribute("alt", t(el.getAttribute("data-i18n-alt")));
    });
    if (document.documentElement) {
      document.documentElement.lang = state.htmlLang || "en";
    }
    if (state.strings["app.title"]) {
      document.title = t("app.title");
    }
  }

  function setBundle(bundle) {
    if (!bundle) return;
    state.locale = bundle.locale || state.locale;
    state.preference = bundle.preference || state.preference;
    state.htmlLang = bundle.html_lang || state.locale;
    state.strings = bundle.strings || {};
    applyStatic(document);
  }

  global.DS3I18N = {
    t,
    applyStatic,
    setBundle,
    get locale() {
      return state.locale;
    },
    get preference() {
      return state.preference;
    },
  };
})(window);
