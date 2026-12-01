/** Settings: language, spoken guidance, account facts, prototype disclosures. */

import { api, store } from "../api.js";
import { el, esc } from "../dom.js";
import { icon as iconFn } from "../icons.js";
import { LANGUAGES, t } from "../i18n.js";
import { speak, voiceSupport } from "../voice.js";

function roleLabel(role, lang) {
  const key = `auth.${role}`;
  const label = t(lang, key);
  return label === key ? role : label;
}

export async function view(ctx) {
  const { lang } = ctx;
  const [me, health] = await Promise.all([
    api.me(),
    api.health().catch(() => null),
  ]);

  const org = me.collector_profile?.centre_name || me.recycler_profile?.company_name || "";

  const languageOptions = LANGUAGES.map(
    (language) => `<input type="radio" name="lang" id="lang-${language.code}" value="${language.code}" ${lang === language.code ? "checked" : ""}>
      <label for="lang-${language.code}">${esc(language.label)}</label>`,
  ).join("");

  const voiceDisabled = !voiceSupport.supported;

  const node = el(`
    <div>
      <div class="page-head">
        <div>
          <h1>${esc(t(lang, "settings.title"))}</h1>
          <p class="sub">${esc(t(lang, "settings.language_note"))}</p>
        </div>
      </div>

      <div class="settings-grid">
        <section class="card" aria-labelledby="lang-head">
          <h2 id="lang-head">${esc(t(lang, "settings.language"))}</h2>
          <p class="small muted" style="margin:4px 0 12px">${esc(t(lang, "settings.language_note"))}</p>
          <fieldset class="seg">
            <legend class="visually-hidden">${esc(t(lang, "settings.language"))}</legend>
            ${languageOptions}
          </fieldset>

          <div class="hairline"></div>

          <h2 id="voice-head">${esc(t(lang, "settings.voice"))}</h2>
          <p class="small muted" style="margin:4px 0 12px">${esc(t(lang, "settings.voice_note"))}</p>
          <label class="check">
            <input type="checkbox" name="voice" ${voiceSupport.supported && store.voiceOn ? "checked" : ""} ${voiceDisabled ? "disabled" : ""}>
            <span>${esc(t(lang, "settings.on"))}</span>
          </label>
          <p class="help ${voiceDisabled ? "help--error" : ""}">${esc(voiceDisabled ? t(lang, "settings.voice_unsupported") : "")}</p>
        </section>

        <section class="card" aria-labelledby="account-head">
          <h2 id="account-head">${esc(t(lang, "settings.account"))}</h2>
          <div class="profile-head" style="margin:12px 0 16px">
            <span class="avatar">${esc((me.display_name || "?").slice(0, 1).toUpperCase())}</span>
            <div>
              <p><b>${esc(me.display_name)}</b></p>
              <p class="small muted">${esc(me.username)} · ${esc(roleLabel(me.role, lang))}</p>
            </div>
          </div>
          <dl class="kv">
            <dt>${esc(t(lang, "settings.role"))}</dt><dd>${esc(roleLabel(me.role, lang))}</dd>
            <dt>${esc(t(lang, "settings.demo_account"))}</dt><dd>${esc(me.is_demo ? t(lang, "settings.yes") : t(lang, "settings.no"))}</dd>
            ${org ? `<dt>${esc(t(lang, "auth.company"))}</dt><dd>${esc(org)}</dd>` : ""}
            ${me.collector_profile?.location_label ? `<dt>${esc(t(lang, "settings.location"))}</dt><dd>${esc(me.collector_profile.location_label)}</dd>` : ""}
          </dl>
          <div class="hairline"></div>
          <button class="btn btn--quiet" type="button" data-signout>${iconFn("logout", 18)}${esc(t(lang, "settings.signout"))}</button>
        </section>

        <section class="card" aria-labelledby="proto-head">
          <h2 id="proto-head">${esc(t(lang, "settings.prototype"))}</h2>
          <p class="small" style="margin-top:8px">${esc(t(lang, "settings.prototype_body"))}</p>
          <div class="banner banner--caution" style="margin-top:12px">
            ${iconFn("shield", 20)}
            <span>${esc(t(lang, "admin.payments_note"))}</span>
          </div>
          <div class="hairline"></div>
          <h2 style="font-size:var(--text-lg)">${esc(t(lang, "settings.not_built"))}</h2>
          <p class="small muted" style="margin-top:6px">${esc(t(lang, "settings.not_built_body"))}</p>
        </section>

        <section class="card" aria-labelledby="runtime-head">
          <h2 id="runtime-head">${esc(t(lang, "settings.runtime"))}</h2>
          <dl class="kv" style="margin-top:12px">
            <dt>${esc(t(lang, "settings.version"))}</dt><dd>${esc(health ? health.version : t(lang, "common.none"))}</dd>
            <dt>${esc(t(lang, "settings.provider"))}</dt><dd>${esc(health ? health.prediction_provider : t(lang, "common.none"))}</dd>
            <dt>${esc(t(lang, "settings.database"))}</dt><dd>${esc(health ? health.database : t(lang, "common.none"))}</dd>
          </dl>
          <p class="tiny muted" style="margin-top:8px">${esc(health ? health.inference_note : "")}</p>
        </section>
      </div>
    </div>
  `);

  node.querySelectorAll("input[name=lang]").forEach((input) => {
    input.addEventListener("change", () => {
      if (input.checked) ctx.setLanguage(input.value);
    });
  });

  const voiceBox = node.querySelector("input[name=voice]");
  if (!voiceDisabled) {
    voiceBox.addEventListener("change", () => {
      ctx.setVoice(voiceBox.checked);
      if (voiceBox.checked) speak(t(lang, "settings.voice_note"), lang, { force: true });
    });
  }

  node.querySelector("[data-signout]").addEventListener("click", () => ctx.signOut());

  return node;
}
