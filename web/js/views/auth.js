/** Sign-in, demo accounts, and self-registration. */

import { api, ApiError, store } from "../api.js";
import { el, esc, setBusy } from "../dom.js";
import { icon } from "../icons.js";
import { t } from "../i18n.js";

const DEMO_PASSWORD = "demo1234";

const DEMO = [
  { username: "collector_demo", role: "collector", icon: "user" },
  { username: "recycler_demo", role: "recycler", icon: "building" },
  { username: "admin_demo", role: "admin", icon: "shield" },
];

const LEGEND = [
  { key: "pcb", n: 1, icon: "board", tint: "pcb" },
  { key: "battery", n: 2, icon: "battery", tint: "battery" },
  { key: "copper_motor", n: 3, icon: "motor", tint: "copper_motor" },
  { key: "cable", n: 4, icon: "cable", tint: "cable" },
  { key: "display", n: 5, icon: "display", tint: "display" },
  { key: "glass_plastic", n: 6, icon: "glass", tint: "glass_plastic" },
  { key: "unknown", n: null, icon: "question", tint: "unknown" },
];

function legend(lang) {
  const rows = LEGEND.map(
    (c) => `<li class="legend__row">
      <span class="legend__mark tint--${c.tint}">${icon(c.icon, 18)}</span>
      <span class="legend__text">${esc(t(lang, `category_short.${c.key}`))}</span>
      <span class="legend__n num">${c.n ? `Crate ${c.n}` : t(lang, "crates.review_title")}</span>
    </li>`,
  ).join("");
  return `<ul class="legend" aria-label="${esc(t(lang, "home.crates_title"))}">${rows}</ul>`;
}

function loginError(lang, error) {
  if (error instanceof ApiError) {
    if (error.status === 401) return t(lang, "auth.error_invalid");
    if (error.status === 409) return t(lang, "auth.error_taken");
    if (error.status === 0) return t(lang, "common.error_body");
    if (error.status === 403 && typeof error.detail === "string") return error.detail;
  }
  return t(lang, "auth.error_login_generic");
}

function registerError(lang, error) {
  if (error instanceof ApiError) {
    if (error.status === 409) return t(lang, "auth.error_taken");
    if (error.status === 422) return t(lang, "auth.error_weak");
    if (error.status === 0) return t(lang, "common.error_body");
    if (error.status === 403 && typeof error.detail === "string") return error.detail;
  }
  return t(lang, "auth.error_register_generic");
}

export function view(ctx) {
  const { lang } = ctx;

  const demoButtons = DEMO.map(
    (d) => `<button class="demo-account" type="button" data-demo="${d.username}">
      ${icon(d.icon, 20)}
      <span><b>${esc(t(lang, `auth.${d.role}`))}</b><span>${esc(t(lang, `auth.${d.role}_desc`))}</span></span>
      ${icon("chevron", 18)}
    </button>`,
  ).join("");

  const node = el(`
    <div class="auth">
      <section class="auth__brand" aria-labelledby="auth-title">
        <h1 id="auth-title">${esc(t(lang, "brand.tagline"))}</h1>
        <p class="lead">${esc(t(lang, "brand.intro"))}</p>
        <div class="auth__shelf">${legend(lang)}</div>
        <p class="auth__note">${esc(t(lang, "brand.demo_note"))}</p>
      </section>

      <section class="card auth__form" aria-labelledby="signin-title">
        <div>
          <h2 id="signin-title">${esc(t(lang, "auth.signin_title"))}</h2>
          <p class="small muted">${esc(t(lang, "auth.signin_sub"))}</p>
        </div>

        <div>
          <div class="spread small"><b>${esc(t(lang, "auth.demo_title"))}</b></div>
          <p class="tiny muted" style="margin:4px 0 8px">${esc(t(lang, "auth.demo_hint"))}</p>
          <div class="auth__demo">${demoButtons}</div>
        </div>

        <div class="divider">${esc(t(lang, "auth.or"))}</div>

        <form class="auth__manual" novalidate>
          <div class="field">
            <label for="login-username">${esc(t(lang, "auth.username"))}</label>
            <input class="input" id="login-username" name="username" autocomplete="username" required>
          </div>
          <div class="field">
            <label for="login-password">${esc(t(lang, "auth.password"))}</label>
            <input class="input" id="login-password" name="password" type="password" autocomplete="current-password" required>
          </div>
          <p class="tiny muted">${esc(t(lang, "auth.demo_password"))}</p>
          <p class="help help--error auth__error" role="alert"></p>
          <button class="btn btn--primary btn--wide" type="submit">${esc(t(lang, "auth.signin_btn"))}</button>
        </form>

        <details class="disclosure auth__register">
          <summary>${esc(t(lang, "auth.no_account"))} ${esc(t(lang, "auth.create"))}</summary>
          <form class="form-grid register-form" novalidate>
            <p class="small muted">${esc(t(lang, "auth.register_sub"))}</p>
            <fieldset class="seg">
              <legend>${esc(t(lang, "auth.role"))}</legend>
              <input type="radio" name="role" id="role-collector" value="collector" checked>
              <label for="role-collector">${esc(t(lang, "auth.collector"))}</label>
              <input type="radio" name="role" id="role-recycler" value="recycler">
              <label for="role-recycler">${esc(t(lang, "auth.recycler"))}</label>
            </fieldset>
            <div class="field">
              <label for="reg-name">${esc(t(lang, "auth.name"))}</label>
              <input class="input" id="reg-name" name="display_name" autocomplete="name" required maxlength="80">
            </div>
            <div class="field" data-company hidden>
              <label for="reg-company">${esc(t(lang, "auth.company"))}</label>
              <input class="input" id="reg-company" name="company_name" maxlength="120">
            </div>
            <div class="field">
              <label for="reg-username">${esc(t(lang, "auth.username"))}</label>
              <input class="input" id="reg-username" name="username" autocomplete="username" required minlength="3" maxlength="32">
            </div>
            <div class="field">
              <label for="reg-password">${esc(t(lang, "auth.password"))}</label>
              <input class="input" id="reg-password" name="password" type="password" autocomplete="new-password" required minlength="8">
            </div>
            <p class="help help--error register-error" role="alert"></p>
            <button class="btn btn--quiet" type="submit">${esc(t(lang, "auth.register_btn"))}</button>
          </form>
        </details>
      </section>
    </div>
  `);

  const loginForm = node.querySelector(".auth__manual");
  const loginErrorLine = node.querySelector(".auth__error");
  const registerForm = node.querySelector(".register-form");
  const registerErrorLine = node.querySelector(".register-error");
  const companyField = node.querySelector("[data-company]");

  async function doLogin(username, password) {
    const data = await api.login(username, password);
    store.signIn(data.access_token, data.user);
    ctx.completeLogin(data.user);
  }

  node.querySelectorAll("[data-demo]").forEach((button) => {
    button.addEventListener("click", async () => {
      const username = button.dataset.demo;
      loginErrorLine.textContent = "";
      node.querySelectorAll("[data-demo]").forEach((b) => setBusy(b, true));
      try {
        await doLogin(username, DEMO_PASSWORD);
      } catch (error) {
        loginErrorLine.textContent = loginError(lang, error);
        node.querySelectorAll("[data-demo]").forEach((b) => setBusy(b, false));
      }
    });
  });

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    loginErrorLine.textContent = "";
    const username = loginForm.elements.username.value.trim();
    const password = loginForm.elements.password.value;
    if (!username || !password) {
      loginErrorLine.textContent = t(lang, "auth.error_invalid");
      return;
    }
    const button = loginForm.querySelector("button[type=submit]");
    setBusy(button, true, t(lang, "common.loading"));
    try {
      await doLogin(username, password);
    } catch (error) {
      loginErrorLine.textContent = loginError(lang, error);
      setBusy(button, false);
    }
  });

  registerForm.querySelectorAll("input[name=role]").forEach((radio) => {
    radio.addEventListener("change", () => {
      companyField.hidden = registerForm.elements.role.value !== "recycler";
    });
  });

  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    registerErrorLine.textContent = "";
    const fields = registerForm.elements;
    const role = fields.role.value;
    const body = {
      username: fields.username.value.trim(),
      password: fields.password.value,
      display_name: fields.display_name.value.trim(),
      role,
      language: lang,
    };
    if (role === "recycler") body.company_name = fields.company_name.value.trim() || body.display_name;
    if (!body.username || !body.password || !body.display_name) {
      registerErrorLine.textContent = t(lang, "auth.error_register_generic");
      return;
    }
    const button = registerForm.querySelector("button[type=submit]");
    setBusy(button, true, t(lang, "common.loading"));
    try {
      await api.register(body);
      await doLogin(body.username, body.password);
    } catch (error) {
      registerErrorLine.textContent = registerError(lang, error);
      setBusy(button, false);
    }
  });

  return node;
}
