/** Collector home: today's work, the crate shelf, recent scans, pickups. */

import { api } from "../api.js";
import { crateTile, el, esc, fmtDateTime, fmtInt, statCell, statusChip } from "../dom.js";
import { icon as iconFn, categoryIcon } from "../icons.js";
import { t, categoryName } from "../i18n.js";

function scanRow(scan, lang) {
  const category = scan.predicted || scan.confirmed_category;
  const title = category ? categoryName(category, lang) : scan.predicted_label || t(lang, "category.unknown");
  const place = scan.predicted_crate_number
    ? `${t(lang, "scan.crate_label", { n: scan.predicted_crate_number })} · `
    : "";
  return `<li class="row">
    <span class="row__icon">${category ? categoryIcon(category, 18) : iconFn("question", 18)}</span>
    <span class="row__main">
      <span class="row__title">${esc(title)}</span>
      <span class="row__meta">${esc(place)}${esc(fmtDateTime(scan.created_at, lang))}</span>
    </span>
    <span class="row__side">${statusChip(scan.status, lang)}</span>
  </li>`;
}

export async function view(ctx) {
  const { lang } = ctx;
  const summary = await api.collectorSummary();
  const { stats, crates } = summary;

  const alertCount = stats.open_hazard_alerts;
  const alerts = alertCount > 0
    ? `<div class="banner banner--danger" role="status">
        ${iconFn("alert", 20)}
        <span><strong>${esc(alertCount === 1 ? t(lang, "home.alerts_banner_one") : t(lang, "home.alerts_banner", { n: alertCount }))}</strong><br>
        <a href="#/crates">${esc(t(lang, "home.alerts_action"))}</a></span>
      </div>`
    : "";

  const shelf = crates
    .map((row) => crateTile(row.category, { count: row.item_count, weight: row.weight_kg, lang }))
    .join("");

  const recent = summary.recent_scans.length
    ? `<ul class="rows">${summary.recent_scans.map((scan) => scanRow(scan, lang)).join("")}</ul>`
    : `<div class="empty">
        ${iconFn("camera_off", 24)}
        <h3>${esc(t(lang, "home.recent_empty_title"))}</h3>
        <p>${esc(t(lang, "home.recent_empty_body"))}</p>
        <a class="btn btn--primary" href="#/scan">${iconFn("scan", 18)}${esc(t(lang, "home.recent_empty_action"))}</a>
      </div>`;

  const node = el(`
    <div>
      <div class="page-head">
        <div>
          <h1>${esc(t(lang, "home.greeting", { name: summary.collector.display_name || "" }))}</h1>
          <p class="sub">${esc(t(lang, "home.sub"))}</p>
        </div>
        <a class="btn btn--primary" href="#/scan">${iconFn("scan", 20)}${esc(t(lang, "home.scan_cta"))}</a>
      </div>

      ${alerts}

      <section class="section" aria-label="${esc(t(lang, "home.crates_title"))}">
        <div class="stats">
          ${statCell(fmtInt(stats.scans_today, lang), t(lang, "home.stat_today"))}
          ${statCell(fmtInt(stats.items_in_crates, lang), t(lang, "home.stat_items"))}
          ${statCell(fmtInt(stats.needs_review, lang), t(lang, "home.stat_review"))}
          ${statCell(fmtInt(stats.open_hazard_alerts, lang), t(lang, "home.stat_alerts"))}
        </div>
      </section>

      <section class="section" aria-labelledby="shelf-title">
        <div class="section-head">
          <h2 id="shelf-title">${esc(t(lang, "home.crates_title"))}</h2>
          <p class="sub">${esc(t(lang, "home.crates_sub"))}</p>
        </div>
        <div class="crate-shelf">${shelf}</div>
      </section>

      <div class="home-grid">
        <section class="section" aria-labelledby="recent-title">
          <div class="section-head">
            <h2 id="recent-title">${esc(t(lang, "home.recent_title"))}</h2>
          </div>
          ${recent}
        </section>

        <section class="section" aria-labelledby="pay-title">
          <div class="section-head">
            <h2 id="pay-title">${esc(t(lang, "home.pickups_title"))}</h2>
          </div>
          <div class="card">
            <div class="report-line"><span>${esc(t(lang, "home.pickups_completed"))}</span><b>${fmtInt(stats.completed_pickups, lang)}</b></div>
            <div class="report-line"><span>${esc(t(lang, "home.earnings"))}</span><b>₹${esc(Number(stats.earnings).toLocaleString(lang === "hi" ? "hi-IN" : "en-IN"))}</b></div>
            <p class="tiny muted" style="margin-top:8px">${esc(t(lang, "home.earnings_note"))}</p>
          </div>
          <div class="empty" style="margin-top:12px">
            ${iconFn("inbox", 22)}
            <p>${esc(t(lang, "home.pickups_empty"))}</p>
            <div class="page-actions">
              <a class="btn btn--quiet" href="#/crates">${esc(t(lang, "nav.crates"))}</a>
              <a class="btn btn--quiet" href="#/market">${iconFn("market", 18)}${esc(t(lang, "nav.market"))}</a>
            </div>
          </div>
        </section>
      </div>
    </div>
  `);

  return node;
}
