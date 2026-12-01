/** Admin overview: accounts, review queue, verification and audit activity. */

import { api } from "../api.js";
import { el, esc, fmtDateTime, fmtInt, statCell, statusChip } from "../dom.js";
import { icon as iconFn } from "../icons.js";
import { categoryName, t } from "../i18n.js";

function roleLabel(role, lang) {
  const key = `auth.${role}`;
  const label = t(lang, key);
  return label === key ? role : label;
}

function reviewRows(queue, lang) {
  if (!queue.length) {
    return `<tr><td colspan="5"><span class="muted">${esc(t(lang, "admin.queue_empty"))}</span></td></tr>`;
  }
  return queue
    .map((scan) => {
      const category = scan.predicted;
      const predicted = category ? categoryName(category, lang) : scan.predicted_label || t(lang, "category.unknown");
      const reasonKey = `reasons.${scan.review_reason || ""}`;
      const reasonText = scan.review_reason ? t(lang, reasonKey) : "";
      const reason = reasonText && !reasonText.startsWith("reasons.") ? reasonText : t(lang, "scan.review_badge");
      return `<tr>
        <td>${esc(scan.collector?.display_name || "—")}</td>
        <td>${esc(predicted)}</td>
        <td>${esc(reason)}</td>
        <td>${esc(fmtDateTime(scan.created_at, lang))}</td>
        <td>${statusChip(scan.status, lang)}</td>
      </tr>`;
    })
    .join("");
}

function userRows(users, lang) {
  return users
    .map(
      (user) => `<tr>
        <td>${esc(user.display_name)}<br><span class="tiny muted">${esc(user.username)}</span></td>
        <td>${esc(roleLabel(user.role, lang))}</td>
        <td>${user.is_demo ? `<span class="chip chip--review">${esc(t(lang, "admin.demo_flag"))}</span>` : esc(t(lang, "settings.no"))}</td>
        <td>${esc(fmtDateTime(user.created_at, lang))}</td>
      </tr>`,
    )
    .join("");
}

export async function view(ctx) {
  const { lang } = ctx;
  const [summary, queue, users] = await Promise.all([
    api.adminSummary(),
    api.adminReview(),
    api.adminUsers(),
  ]);

  const roleBreakdown = Object.entries(summary.users)
    .map(([role, count]) => `<span class="chip">${esc(roleLabel(role, lang))} · ${fmtInt(count, lang)}</span>`)
    .join("");

  const events = summary.recent_events.length
    ? summary.recent_events
        .map(
          (event) => `<li class="row">
            <span class="row__icon">${iconFn("activity", 18)}</span>
            <span class="row__main">
              <span class="row__title">${esc(event.action)}</span>
              <span class="row__meta">${esc(event.entity_type)} #${esc(event.entity_id)} · ${esc(fmtDateTime(event.created_at, lang))}</span>
            </span>
          </li>`,
        )
        .join("")
    : `<li class="row"><span class="row__main"><span class="row__meta">${esc(t(lang, "admin.no_events"))}</span></span></li>`;

  const node = el(`
    <div>
      <div class="page-head">
        <div>
          <h1>${esc(t(lang, "admin.title"))}</h1>
          <p class="sub">${esc(t(lang, "admin.sub"))}</p>
        </div>
      </div>

      <section class="section stats stats--auto" aria-label="${esc(t(lang, "admin.title"))}">
        ${statCell(fmtInt(summary.users_total, lang), t(lang, "admin.users_total"))}
        ${statCell(fmtInt(summary.pending_recycler_verifications, lang), t(lang, "admin.pending_verifications"))}
        ${statCell(fmtInt(summary.review_queue, lang), t(lang, "admin.review_queue"))}
        ${statCell(fmtInt(summary.open_hazard_alerts, lang), t(lang, "admin.open_alerts"))}
        ${statCell(fmtInt(summary.open_lots, lang), t(lang, "admin.open_lots"))}
        ${statCell(fmtInt(summary.active_bids, lang), t(lang, "admin.active_bids"))}
      </section>

      <section class="section" aria-labelledby="queue-head">
        <div class="section-head">
          <h2 id="queue-head">${esc(t(lang, "admin.queue_title"))}</h2>
          <p class="sub">${esc(t(lang, "crates.review_body"))}</p>
        </div>
        <div class="card">
          <div class="table-wrap">
            <table>
              <caption class="visually-hidden">${esc(t(lang, "admin.queue_title"))}</caption>
              <thead><tr>
                <th>${esc(t(lang, "admin.collector"))}</th>
                <th>${esc(t(lang, "admin.predicted"))}</th>
                <th>${esc(t(lang, "admin.reason"))}</th>
                <th>${esc(t(lang, "admin.time"))}</th>
                <th>${esc(t(lang, "crates.status"))}</th>
              </tr></thead>
              <tbody>${reviewRows(queue, lang)}</tbody>
            </table>
          </div>
        </div>
        <p class="tiny muted" style="margin-top:8px">${esc(t(lang, "admin.queue_note"))}</p>
      </section>

      <div class="home-grid">
        <section class="section" aria-labelledby="accounts-head">
          <div class="section-head">
            <h2 id="accounts-head">${esc(t(lang, "admin.accounts_title"))}</h2>
          </div>
          <div class="cluster" style="margin-bottom:12px">${roleBreakdown}</div>
          <div class="card">
            <div class="table-wrap">
              <table>
                <caption class="visually-hidden">${esc(t(lang, "admin.accounts_title"))}</caption>
                <thead><tr>
                  <th>${esc(t(lang, "auth.name"))}</th>
                  <th>${esc(t(lang, "admin.role"))}</th>
                  <th>${esc(t(lang, "admin.demo_flag"))}</th>
                  <th>${esc(t(lang, "admin.created"))}</th>
                </tr></thead>
                <tbody>${userRows(users, lang)}</tbody>
              </table>
            </div>
          </div>
        </section>

        <section class="section" aria-labelledby="activity-head">
          <div class="section-head">
            <h2 id="activity-head">${esc(t(lang, "admin.recent"))}</h2>
          </div>
          <div class="card">
            <ul class="rows">${events}</ul>
          </div>
          <div class="card card--flat" style="margin-top:12px">
            <div class="report-line"><span>${esc(t(lang, "admin.demo_payments"))}</span><b>${fmtInt(summary.demo_payments_count, lang)}</b></div>
            <div class="report-line"><span>${esc(t(lang, "home.earnings"))}</span><b>₹${esc(Number(summary.demo_payments_total).toLocaleString(lang === "hi" ? "hi-IN" : "en-IN"))}</b></div>
            <p class="tiny muted" style="margin-top:8px">${esc(t(lang, "admin.payments_note"))}</p>
          </div>
        </section>
      </div>
    </div>
  `);

  return node;
}
