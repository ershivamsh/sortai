/**
 * SortAI client shell: hash router, role-based tabs, session lifecycle.
 * Views own their data fetching and their four states (loading, empty,
 * error, full); this file owns navigation, language and the frame.
 */

import { api, ApiError, setUnauthorizedHandler, store } from "./api.js";
import { el, errorPanel, esc, skeleton } from "./dom.js";
import { icon } from "./icons.js";
import { t } from "./i18n.js";
import { stopSpeaking } from "./voice.js";

import * as authView from "./views/auth.js";
import * as homeView from "./views/home.js";
import * as scanView from "./views/scan.js";
import * as cratesView from "./views/crates.js";
import * as marketView from "./views/market.js";
import * as recyclerView from "./views/recycler.js";
import * as adminView from "./views/admin.js";
import * as settingsView from "./views/settings.js";

const ROUTES = {
  login: { view: authView.view, title: "auth.signin_title", public: true },
  home: { view: homeView.view, title: "nav.home", roles: ["collector", "shop_owner"] },
  scan: { view: scanView.view, title: "nav.scan", roles: ["collector", "shop_owner"] },
  crates: { view: cratesView.view, title: "nav.crates", roles: ["collector", "shop_owner"] },
  market: { view: marketView.view, title: "market.title", roles: ["collector", "shop_owner", "recycler"] },
  recycler: { view: recyclerView.view, title: "nav.dashboard", roles: ["recycler"] },
  admin: { view: adminView.view, title: "nav.overview", roles: ["admin"] },
  settings: { view: settingsView.view, title: "nav.settings", roles: null },
};

const TABS = {
  collector: [
    { route: "home", icon: "home" },
    { route: "scan", icon: "scan" },
    { route: "crates", icon: "crates" },
    { route: "market", icon: "market" },
    { route: "settings", icon: "settings" },
  ],
  shop_owner: [
    { route: "home", icon: "home" },
    { route: "scan", icon: "scan" },
    { route: "crates", icon: "crates" },
    { route: "market", icon: "market" },
    { route: "settings", icon: "settings" },
  ],
  recycler: [
    { route: "recycler", icon: "dashboard", label: "nav.dashboard" },
    { route: "market", icon: "market" },
    { route: "settings", icon: "settings" },
  ],
  admin: [
    { route: "admin", icon: "shield", label: "nav.overview" },
    { route: "settings", icon: "settings" },
  ],
};

const state = {
  user: store.user,
  lang: store.lang,
  renderToken: 0,
};

function defaultRoute(user = state.user) {
  if (!user) return "login";
  if (user.role === "recycler") return "recycler";
  if (user.role === "admin") return "admin";
  return "home";
}

function defaultHash(user = state.user) {
  return `#/${defaultRoute(user)}`;
}

function navigate(hash) {
  if (location.hash === hash) {
    renderRoute();
    return;
  }
  location.hash = hash;
}

function parseRoute() {
  const raw = location.hash || "";
  const match = raw.match(/^#\/([a-z-]+)(?:\?(.*))?$/);
  if (!match) return { name: defaultRoute(), params: new URLSearchParams() };
  const name = match[1];
  return { name: ROUTES[name] ? name : defaultRoute(), params: new URLSearchParams(match[2] || "") };
}

/* ------------------------------------------------------------------ */
/* frame                                                               */
/* ------------------------------------------------------------------ */

function buildShell() {
  const { user, lang } = state;
  const authed = Boolean(user);
  const tabs = authed && TABS[user.role] ? TABS[user.role] : [];
  const tabMarkup = tabs
    .map(
      (tab) => `<a class="tab" href="#/${tab.route}" data-tab="${tab.route}">
        ${icon(tab.icon, 18)}<span>${esc(t(lang, tab.label || `nav.${tab.route}`))}</span>
      </a>`,
    )
    .join("");

  const nextLang = lang === "hi" ? "en" : "hi";
  const nextLangLabel = lang === "hi" ? "English" : "हिंदी";

  return el(`
    <div class="app">
      <a class="skip" href="#view">${esc(t(lang, "common.skip"))}</a>
      <header class="top">
        <div class="appbar">
          <a class="wordmark" href="${authed ? defaultHash() : "#/login"}">
            ${icon("logo", 26)}<span>SortAI</span>
          </a>
          ${authed && user.is_demo ? `<span class="demo-chip">${esc(t(lang, "common.demo"))}</span>` : ""}
          <div class="appbar__right">
            <button class="lang-btn" type="button" data-lang="${nextLang}" lang="${nextLang}">${esc(nextLangLabel)}</button>
            ${authed ? `<button class="icon-btn" type="button" data-signout aria-label="${esc(t(lang, "settings.signout"))}" title="${esc(t(lang, "settings.signout"))}">${icon("logout", 20)}</button>` : ""}
          </div>
        </div>
        ${tabs.length ? `<nav class="tabs" aria-label="${esc(t(lang, "nav.main"))}">${tabMarkup}</nav>` : ""}
      </header>

      <div class="net-banner" data-net hidden>
        <div class="banner banner--caution">${icon("wifi_off", 20)}<span>${esc(t(lang, "common.offline"))}</span></div>
      </div>

      <main class="page" id="view"></main>

      <footer class="appfoot">
        <div class="appfoot__inner">
          <span>${esc(t(lang, "footer.note"))}</span>
          <a href="/api/docs">${esc(t(lang, "footer.docs"))}</a>
        </div>
      </footer>

      <p class="visually-hidden" id="route-live" aria-live="polite"></p>
    </div>
  `);
}

function renderShell() {
  const root = document.getElementById("app");
  root.replaceChildren(buildShell());
  document.documentElement.lang = state.lang;

  const langButton = root.querySelector("[data-lang]");
  if (langButton) langButton.addEventListener("click", () => setLanguage(langButton.dataset.lang));

  const signout = root.querySelector("[data-signout]");
  if (signout) signout.addEventListener("click", signOut);

  updateNetwork();
}

function updateNetwork() {
  const banner = document.querySelector("[data-net]");
  if (banner) banner.hidden = navigator.onLine !== false;
}

/* ------------------------------------------------------------------ */
/* routing                                                             */
/* ------------------------------------------------------------------ */

function ctxFor(route) {
  return {
    lang: state.lang,
    user: state.user,
    params: route.params,
    navigate,
    completeLogin,
    signOut,
    setLanguage,
    setVoice,
  };
}

function markActive(routeName) {
  document.querySelectorAll("[data-tab]").forEach((tab) => {
    if (tab.dataset.tab === routeName) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  });
}

function messageFor(error) {
  if (error instanceof ApiError) {
    if (error.status === 403) return t(state.lang, "common.forbidden");
    if (error.status === 0) return t(state.lang, "common.offline_error");
    if (error.status === 404) return t(state.lang, "common.not_found");
    if (typeof error.detail === "string") return error.detail;
  }
  return t(state.lang, "common.error_body");
}

async function renderRoute() {
  const route = parseRoute();
  const page = document.getElementById("view");
  if (!page) return;

  if (!state.user && route.name !== "login") {
    navigate("#/login");
    return;
  }
  if (state.user && route.name === "login") {
    navigate(defaultHash());
    return;
  }
  const config = ROUTES[route.name];
  if (config.roles && state.user && !config.roles.includes(state.user.role)) {
    navigate(defaultHash());
    return;
  }

  markActive(route.name === "settings" ? "settings" : route.name);
  document.title = `${t(state.lang, config.title)} · SortAI`;

  const token = ++state.renderToken;
  page.replaceChildren(skeleton(state.lang, 4));

  try {
    const node = await config.view(ctxFor(route));
    if (token !== state.renderToken) return;
    page.replaceChildren(node);
    finishRender(route.name);
  } catch (error) {
    if (token !== state.renderToken) return;
    page.replaceChildren(
      errorPanel({
        lang: state.lang,
        message: messageFor(error),
        onRetry: renderRoute,
      }),
    );
  }
}

function finishRender(routeName) {
  const heading = document.querySelector("#view h1, #view h2");
  if (heading) {
    heading.setAttribute("tabindex", "-1");
    heading.focus({ preventScroll: true });
  }
  const live = document.getElementById("route-live");
  if (live && heading) live.textContent = heading.textContent;
  window.scrollTo({ top: 0, behavior: "auto" });
  markActive(routeName);
}

/* ------------------------------------------------------------------ */
/* session and language                                                */
/* ------------------------------------------------------------------ */

function completeLogin(user) {
  state.user = user;
  if (user.language === "en" || user.language === "hi") {
    state.lang = user.language;
    store.setLang(state.lang);
  }
  renderShell();
  navigate(defaultHash(user));
}

function signOut() {
  stopSpeaking();
  store.signOut();
  state.user = null;
  renderShell();
  navigate("#/login");
}

function setLanguage(lang) {
  if (lang !== "en" && lang !== "hi") return;
  state.lang = lang;
  store.setLang(lang);
  document.documentElement.lang = lang;
  stopSpeaking();
  if (state.user) {
    api
      .setLanguage(lang)
      .then((user) => {
        state.user = user;
        store.updateUser(user);
      })
      .catch(() => {
        /* the preference is kept locally even if saving fails */
      });
  }
  renderShell();
  renderRoute();
}

function setVoice(on) {
  store.setVoice(on);
  if (!on) stopSpeaking();
}

/* ------------------------------------------------------------------ */
/* boot                                                                */
/* ------------------------------------------------------------------ */

async function boot() {
  if (store.token) {
    try {
      state.user = await api.me();
      store.updateUser(state.user);
      if (state.user.language === "en" || state.user.language === "hi") {
        state.lang = state.user.language;
        store.setLang(state.lang);
      }
    } catch {
      state.user = null;
      store.signOut();
    }
  }

  setUnauthorizedHandler(() => {
    state.user = null;
    renderShell();
    if (location.hash !== "#/login") navigate("#/login");
  });

  renderShell();
  await renderRoute();

  window.addEventListener("hashchange", () => {
    stopSpeaking();
    renderRoute();
  });
  window.addEventListener("online", updateNetwork);
  window.addEventListener("offline", updateNetwork);
}

boot();
