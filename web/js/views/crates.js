/** Crate inventory: per-category weight, threshold progress, review queue. */

import { api } from "../api.js";
import {
  el,
  emptyPanel,
  esc,
  fmtDateTime,
  fmtInt,
  fmtKg,
  fmtPercent,
  statusChip,
} from "../dom.js";
import { icon as iconFn, categoryIcon } from "../icons.js";
import { categoryName, t } from "../i18n.js";

function itemNoun(count, lang) {
  if (lang === "hi") return t(lang, "common.items_label");
  return count === 1 ? "item" : "items";
}

function itemRow(item, lang) {
  return `<tr>
    <td class="num">${item.weight_kg != null ? esc(fmtKg(item.weight_kg, lang)) : `<span class="muted">${esc(t(lang, "common.not_weighed"))}</span>`}</td>
    <td class="num">${item.confidence != null ? esc(fmtPercent(item.confidence)) : esc(t(lang, "common.none"))}</td>
    <td>${esc(fmtDateTime(item.created_at, lang))}</td>
    <td>${statusChip(item.status, lang)}</td>
  </tr>`;
}

function crateBlock(row, index, lang) {
  const category = row.category;
  const threshold = row.threshold_kg;
  const progress = row.progress != null ? Math.round(row.progress * 100) : 0;
  const reached = row.threshold_reached;
  const partial = row.item_count > row.weighed_items;

  const weightSummary = threshold != null
    ? `${fmtKg(row.weight_kg, lang)} / ${fmtKg(threshold, lang)}`
    : fmtKg(row.weight_kg, lang);

  const thresholdLine = threshold != null
    ? `<div class="threshold-line">
        <span>${esc(t(lang, "crates.threshold"))}: <b>${esc(fmtKg(threshold, lang))}</b></span>
        <span>${reached ? `<span class="chip chip--accent">${esc(t(lang, "crates.threshold_reached"))}</span>` : esc(t(lang, "crates.threshold_left", { n: Math.max(0, Math.round((threshold - row.weight_kg) * 10) / 10) }))}</span>
      </div>`
    : "";

  const items = row.items.length
    ? `<div class="table-wrap"><table>
        <caption class="visually-hidden">${esc(categoryName(category, lang))}</caption>
        <thead><tr>
          <th class="num">${esc(t(lang, "crates.weight"))}</th>
          <th class="num">${esc(t(lang, "scan.confidence"))}</th>
          <th>${esc(t(lang, "crates.time"))}</th>
          <th>${esc(t(lang, "crates.status"))}</th>
        </tr></thead>
        <tbody>${row.items.map((item) => itemRow(item, lang)).join("")}</tbody>
      </table></div>`
    : `<p class="small muted" style="padding:8px 0">${esc(t(lang, "crates.empty_body"))}</p>`;

  return `<details class="crate-block tint--${esc(category.key)}" ${row.item_count ? "open" : ""}>
    <summary class="crate-block__summary">
      <span class="crate-section__swatch">${categoryIcon(category, 20)}</span>
      <span class="crate-block__title">${esc(t(lang, "scan.crate_label", { n: category.crate_number }))} — ${esc(categoryName(category, lang))}</span>
      <span class="crate-block__agg"><b>${fmtInt(row.item_count, lang)}</b> ${esc(itemNoun(row.item_count, lang))} · <b>${esc(weightSummary)}</b></span>
      <span class="crate-block__chev">${iconFn("chevron", 18)}</span>
    </summary>
    <div class="crate-block__body">
      ${threshold != null ? `<div class="progress" role="img" aria-label="${esc(`${progress}%`)}"><span style="--fill:${progress / 100}"></span></div>` : ""}
      ${thresholdLine}
      ${partial && row.item_count ? `<p class="tiny muted" style="margin-top:4px">${esc(t(lang, "crates.partial_weight", { n: row.item_count - row.weighed_items }))}</p>` : ""}
      ${items}
    </div>
  </details>`;
}

function reviewRow(scan, lang) {
  const category = scan.predicted;
  const title = category ? categoryName(category, lang) : scan.predicted_label || t(lang, "category.unknown");
  const reasonKey = `reasons.${scan.review_reason || ""}`;
  const reasonText = scan.review_reason ? t(lang, reasonKey) : "";
  const reason = reasonText && !reasonText.startsWith("reasons.") ? reasonText : t(lang, "scan.review_badge");
  return `<li class="row">
    <span class="row__icon">${category ? categoryIcon(category, 18) : iconFn("question", 18)}</span>
    <span class="row__main">
      <span class="row__title">${esc(title)}</span>
      <span class="row__meta">${esc(reason)} · ${esc(fmtDateTime(scan.created_at, lang))}</span>
    </span>
    <span class="row__side">
      ${statusChip(scan.status, lang)}
      <a class="btn btn--quiet btn--small" href="#/scan?id=${scan.id}">${esc(t(lang, "crates.open"))}</a>
    </span>
  </li>`;
}

export async function view(ctx) {
  const { lang } = ctx;
  const [summary, review] = await Promise.all([api.collectorSummary(), api.collectorReview()]);
  const crates = summary.crates.filter((row) => row.category.crate_number);

  const reviewSection = `<section class="section" aria-labelledby="review-head">
    <div class="section-head">
      <h2 id="review-head">${esc(t(lang, "crates.review_title"))}</h2>
      <p class="sub">${esc(t(lang, "crates.review_body"))}</p>
    </div>
    ${review.length
      ? `<ul class="rows">${review.map((scan) => reviewRow(scan, lang)).join("")}</ul>`
      : `<div class="empty">
          ${iconFn("check", 24)}
          <h3>${esc(t(lang, "crates.review_empty"))}</h3>
        </div>`}
  </section>`;

  const node = el(`
    <div>
      <div class="page-head">
        <div>
          <h1>${esc(t(lang, "crates.title"))}</h1>
          <p class="sub">${esc(t(lang, "crates.sub"))}</p>
        </div>
        <div class="page-actions">
          <a class="btn btn--quiet" href="#/market">${iconFn("market", 18)}${esc(t(lang, "nav.market"))}</a>
          <a class="btn btn--primary" href="#/scan">${iconFn("scan", 20)}${esc(t(lang, "home.scan_cta"))}</a>
        </div>
      </div>

      ${reviewSection}

      <section class="section" aria-label="${esc(t(lang, "crates.title"))}">
        <div class="crate-blocks">
          ${crates.map((row, index) => crateBlock(row, index, lang)).join("")}
        </div>
      </section>
    </div>
  `);

  if (!crates.length) {
    node.querySelector(".crate-blocks").append(
      emptyPanel({
        lang,
        iconName: "crates",
        title: t(lang, "crates.empty_title"),
        body: t(lang, "crates.empty_body"),
      }),
    );
  }

  return node;
}
