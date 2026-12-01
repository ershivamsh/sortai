/** Recycler dashboard: eligibility, handled categories, honest marketplace state. */

import { api } from "../api.js";
import { categoryChip, el, esc, fmtInt, statCell } from "../dom.js";
import { icon as iconFn } from "../icons.js";
import { t } from "../i18n.js";

const VERIFICATION = {
  verified: "recycler.verified",
  pending: "recycler.pending",
  rejected: "recycler.rejected",
  suspended: "recycler.suspended",
};

export async function view(ctx) {
  const { lang } = ctx;
  const summary = await api.recyclerSummary();
  const { recycler, stats, categories_handled: categories } = summary;
  const verified = recycler.verification_status === "verified";

  const verificationLabel = VERIFICATION[recycler.verification_status]
    ? t(lang, VERIFICATION[recycler.verification_status])
    : recycler.verification_status;

  const banner = verified
    ? `<div class="banner banner--info" role="status">
        ${iconFn("shield", 20)}
        <span><strong>${esc(t(lang, "recycler.verified"))}</strong><br>${esc(t(lang, "recycler.note"))}</span>
      </div>`
    : `<div class="banner banner--caution" role="status">
        ${iconFn("clock", 20)}
        <span><strong>${esc(verificationLabel)}</strong><br>${esc(recycler.verification_notes || t(lang, "recycler.note"))}</span>
      </div>`;

  const categorySection = categories.length
    ? `<div class="cluster">${categories.map((category) => categoryChip(category, lang)).join("")}</div>`
    : `<p class="small muted">${esc(t(lang, "recycler.no_categories"))}</p>`;

  const node = el(`
    <div>
      <div class="page-head">
        <div>
          <h1>${esc(t(lang, "recycler.title"))}</h1>
          <p class="sub">${esc(t(lang, "recycler.sub"))}</p>
        </div>
        <span class="chip chip--review">${esc(t(lang, "common.demo"))}</span>
      </div>

      ${banner}

      <section class="section" aria-label="${esc(t(lang, "recycler.verification"))}">
        <div class="stats">
          ${statCell(fmtInt(stats.open_lots, lang), t(lang, "recycler.open_lots"))}
          ${statCell(fmtInt(stats.active_bids, lang), t(lang, "recycler.active_bids"))}
          ${statCell(fmtInt(stats.active_pickups, lang), t(lang, "recycler.active_pickups"))}
          ${statCell(fmtInt(stats.completed_pickups, lang), t(lang, "recycler.completed"))}
        </div>
      </section>

      <div class="home-grid">
        <section class="section" aria-labelledby="lots-head">
          <div class="section-head">
            <h2 id="lots-head">${esc(t(lang, "nav.dashboard"))}</h2>
          </div>
          <div class="empty">
            ${iconFn("inbox", 24)}
            <h3>${esc(t(lang, "recycler.empty_title"))}</h3>
            <p>${esc(t(lang, "recycler.empty_body"))}</p>
          </div>
          <div class="banner banner--review" style="margin-top:12px">
            ${iconFn("alert", 20)}
            <span>${esc(t(lang, "recycler.bidding_later"))}</span>
          </div>
        </section>

        <section class="section" aria-labelledby="cat-head">
          <div class="section-head">
            <h2 id="cat-head">${esc(t(lang, "recycler.categories"))}</h2>
          </div>
          <div class="card">
            <div class="report-line">
              <span>${esc(t(lang, "recycler.verification"))}</span>
              <b>${esc(verificationLabel)}</b>
            </div>
            <div class="report-line">
              <span>${esc(t(lang, "auth.company"))}</span>
              <b>${esc(recycler.company_name || t(lang, "common.none"))}</b>
            </div>
            <div class="report-line">
              <span>${esc(t(lang, "settings.demo_account"))}</span>
              <b>${esc(recycler.is_demo ? t(lang, "settings.yes") : t(lang, "settings.no"))}</b>
            </div>
          </div>
          <h3 style="margin-top:16px;font-size:var(--text-md)">${esc(t(lang, "recycler.categories"))}</h3>
          <div style="margin-top:8px">${categorySection}</div>
        </section>
      </div>
    </div>
  `);

  return node;
}
