/**
 * Marketplace: collectors publish threshold-reached crates; verified recyclers
 * bid; collectors confirm handover; recyclers inspect quality; the prototype
 * records a clearly labelled simulated payment.
 */

import { api, ApiError } from "../api.js";
import { el, esc, fmtDateTime, fmtKg, setBusy, statusChip } from "../dom.js";
import { icon as iconFn, categoryIcon } from "../icons.js";
import { categoryName, t } from "../i18n.js";

function money(value, lang) {
  const n = Number(value || 0);
  try {
    return `₹${n.toLocaleString(lang === "hi" ? "hi-IN" : "en-IN", { maximumFractionDigits: 2 })}`;
  } catch {
    return `₹${n.toFixed(2)}`;
  }
}

function errorMessage(lang, error) {
  if (error instanceof ApiError) {
    if (error.status === 0) return t(lang, "common.offline_error");
    if (error.detail && typeof error.detail === "object" && typeof error.detail.message === "string") {
      return error.detail.message;
    }
    if (typeof error.detail === "string") return error.detail;
  }
  return t(lang, "market.action_failed");
}

function tint(category) {
  return category ? category.key : "unknown";
}

function reload(ctx) {
  ctx.navigate(location.hash || "#/market");
}

function demoBanner(lang) {
  return `<div class="banner banner--info" role="status">
    ${iconFn("shield", 20)}
    <span>${esc(t(lang, "market.demo_note"))}</span>
  </div>`;
}

function errorLine() {
  return `<p class="help help--error" data-error role="alert"></p>`;
}

function progressBar(weight, threshold, lang) {
  if (!threshold) return "";
  const ratio = Math.max(0, Math.min(1, Number(weight || 0) / threshold));
  return `<div class="progress" role="img" aria-label="${esc(
    t(lang, "market.publish_ready", { weight: fmtKg(weight, lang), threshold: fmtKg(threshold, lang) }),
  )}"><span style="--fill:${ratio}"></span></div>`;
}

function paymentPanel(payment, lang) {
  if (!payment) return "";
  return `<div class="payment-box">
    <div class="payment-box__head">
      ${iconFn("rupee", 22)}
      <div>
        <b>${esc(payment.label || t(lang, "market.payment_recorded"))}</b>
        <span class="tiny muted">${esc(t(lang, "market.payment_note"))}</span>
      </div>
      <span class="chip chip--caution">${esc(t(lang, "common.demo"))}</span>
    </div>
    <div class="report-line"><span>${esc(t(lang, "market.agreed"))}</span><b>${esc(money(payment.agreed_amount, lang))}</b></div>
    <div class="report-line"><span>${esc(t(lang, "market.final"))}</span><b>${esc(money(payment.final_amount, lang))}</b></div>
    <div class="report-line"><span>${esc(t(lang, "market.reference"))}</span><b>${esc(payment.reference)}</b></div>
  </div>`;
}

/* ------------------------------------------------------------------ */
/* collector                                                           */
/* ------------------------------------------------------------------ */

function publishCard(row, lang) {
  const category = row.category;
  const key = tint(category);
  const percent = row.threshold_kg ? Math.round((row.weight_kg / row.threshold_kg) * 100) : 0;
  const existing = row.existing_lot_id
    ? `<p class="small">${esc(
        t(lang, "market.publish_existing", {
          code: row.existing_lot_code,
          status: t(lang, `status.${row.existing_lot_status}`),
        }),
      )}</p>`
    : "";
  const shortfall = row.threshold_kg
    ? Math.max(0, Math.round((row.threshold_kg - row.weight_kg) * 10) / 10)
    : 0;
  const state =
    row.ready
      ? `<span class="chip chip--accent">${esc(t(lang, "crates.threshold_reached"))}</span>`
      : row.existing_lot_id
        ? ""
        : `<span class="chip chip--caution">${esc(t(lang, "market.publish_short", { n: shortfall }))}</span>`;

  return `<article class="card market-card tint--${esc(key)}" data-category="${esc(category.key)}">
    <div class="market-card__head">
      <span class="crate-section__swatch">${categoryIcon(category, 22)}</span>
      <div>
        <h3>${esc(categoryName(category, lang))}</h3>
        <p class="tiny muted">${esc(t(lang, "scan.crate_label", { n: category.crate_number }))} · ${esc(
          t(lang, "market.lot_items", { n: row.item_count }),
        )}</p>
      </div>
      <span class="market-card__state">${state}</span>
    </div>
    ${progressBar(row.weight_kg, row.threshold_kg, lang)}
    <p class="small muted">${esc(
      t(lang, "market.publish_ready", {
        weight: fmtKg(row.weight_kg, lang),
        threshold: fmtKg(row.threshold_kg, lang),
      }),
    )}${row.unweighed_items ? `<br>${esc(t(lang, "market.publish_unweighed", { n: row.unweighed_items }))}` : ""}</p>
    ${existing}
    ${row.ready ? `<button class="btn btn--primary" type="button" data-publish="${esc(category.key)}">${iconFn("plus", 18)}${esc(t(lang, "market.publish_action"))}</button>` : ""}
    ${errorLine()}
  </article>`;
}

function bidsSection(lot, lang) {
  if (lot.status !== "open") return "";
  if (!lot.bids.length) {
    return `<div class="market-sub">
      <h4>${esc(t(lang, "market.bids_title"))}</h4>
      <p class="small muted">${esc(t(lang, "market.no_bids"))}</p>
    </div>`;
  }
  const rows = lot.bids
    .map(
      (bid) => `<tr>
        <td>${esc(bid.recycler.company_name || bid.recycler.display_name || "")}</td>
        <td class="num">${esc(money(bid.price_per_unit, lang))}</td>
        <td class="num">${esc(money(bid.estimated_total, lang))}</td>
        <td>${bid.proposed_pickup_at ? esc(fmtDateTime(bid.proposed_pickup_at, lang)) : esc(t(lang, "common.none"))}</td>
        <td>${statusChip(bid.status, lang)}</td>
        <td>${bid.status === "active" && !bid.expired
          ? `<button class="btn btn--quiet btn--small" type="button" data-accept="${bid.id}" data-lot="${lot.id}">${esc(t(lang, "market.accept"))}</button>`
          : ""}</td>
      </tr>`,
    )
    .join("");
  return `<div class="market-sub">
    <h4>${esc(t(lang, "market.bids_title"))}</h4>
    <div class="table-wrap"><table>
      <caption class="visually-hidden">${esc(t(lang, "market.bids_title"))}</caption>
      <thead><tr>
        <th>${esc(t(lang, "auth.recycler"))}</th>
        <th class="num">${esc(t(lang, "market.price_per_kg"))}</th>
        <th class="num">${esc(t(lang, "market.total_estimate"))}</th>
        <th>${esc(t(lang, "market.pickup_date"))}</th>
        <th>${esc(t(lang, "crates.status"))}</th>
        <th></th>
      </tr></thead>
      <tbody>${rows}</tbody>
    </table></div>
    ${errorLine()}
  </div>`;
}

function collectorPickupPanel(pickup, lang) {
  if (!pickup) return "";
  const details = pickup.inspection
    ? `<div class="report-line"><span>${esc(t(lang, "market.purity"))}</span><b>${esc(`${pickup.inspection.purity_percent}%`)}</b></div>
       <div class="report-line"><span>${esc(t(lang, "market.adjustment"))}</span><b>${esc(`${Math.round(pickup.inspection.adjustment_factor * 100)}%`)}</b></div>`
    : "";

  let action = "";
  if (pickup.status === "scheduled") {
    action = `<details class="disclosure" open>
      <summary>${esc(t(lang, "market.mark_collected"))}</summary>
      <form class="bid-form" data-collect data-pickup="${pickup.id}">
        <div class="field">
          <label for="weight-${pickup.id}">${esc(t(lang, "market.actual_weight"))}</label>
          <input class="input" id="weight-${pickup.id}" name="actual_weight" type="number" inputmode="decimal" min="0.001" max="500" step="0.001" required>
        </div>
        <div class="field">
          <label for="note-${pickup.id}">${esc(t(lang, "market.handover_note"))}</label>
          <input class="input" id="note-${pickup.id}" name="note" maxlength="280">
        </div>
        <button class="btn btn--primary" type="submit">${iconFn("check", 18)}${esc(t(lang, "market.mark_collected"))}</button>
        <p class="help help--error" data-error role="alert"></p>
      </form>
    </details>`;
  } else if (pickup.status === "collected") {
    action = `<p class="small muted">${esc(t(lang, "market.waiting_inspection"))}</p>`;
  } else if (pickup.status === "quality_verified") {
    action = `<p class="small muted">${esc(t(lang, "market.waiting_payment"))}</p>`;
  }

  return `<div class="market-sub">
    <h4>${esc(t(lang, "market.pickup_title"))} · ${statusChip(pickup.status, lang)}</h4>
    <div class="report-line"><span>${esc(t(lang, "market.recycler"))}</span><b>${esc(pickup.recycler.display_name || "")}</b></div>
    <div class="report-line"><span>${esc(t(lang, "market.scheduled"))}</span><b>${esc(fmtDateTime(pickup.scheduled_at, lang))}</b></div>
    <div class="report-line"><span>${esc(t(lang, "market.agreed"))}</span><b>${esc(money(pickup.agreed_amount, lang))}</b></div>
    <div class="report-line"><span>${esc(t(lang, "market.actual_weight"))}</span><b>${pickup.actual_weight_kg != null ? esc(fmtKg(pickup.actual_weight_kg, lang)) : esc(t(lang, "common.none"))}</b></div>
    ${details}
    ${action}
    ${paymentPanel(pickup.payment, lang)}
  </div>`;
}

function lotCard(lot, lang) {
  const category = lot.category;
  const key = tint(category);
  return `<article class="card market-lot tint--${esc(key)}" data-lot="${lot.id}">
    <div class="market-lot__head">
      <div>
        <p class="market-lot__code">${esc(lot.code)}</p>
        <h3>${esc(categoryName(category, lang))}</h3>
        <p class="market-meta">
          <span>${esc(t(lang, "scan.crate_label", { n: category.crate_number }))}</span>
          <span>${esc(fmtKg(lot.estimated_weight_kg, lang))}</span>
          <span>${esc(t(lang, "market.lot_items", { n: lot.estimated_units }))}</span>
          <span>${esc(fmtDateTime(lot.published_at, lang))}</span>
        </p>
      </div>
      ${statusChip(lot.status, lang)}
    </div>
    ${lot.description ? `<p class="small muted">${esc(lot.description)}</p>` : ""}
    ${bidsSection(lot, lang)}
    ${collectorPickupPanel(lot.pickup, lang)}
    ${lot.payment ? paymentPanel(lot.payment, lang) : ""}
    ${lot.status === "open" ? `<div class="market-actions">
      <button class="btn btn--danger btn--small" type="button" data-cancel="${lot.id}">${esc(t(lang, "market.cancel_lot"))}</button>
    </div>` : ""}
  </article>`;
}

function collectorView(ctx, market) {
  const { lang } = ctx;
  const publishable = market.publishable.filter((row) => row.item_count > 0);
  const nodes = [];

  nodes.push(`<div class="page-head">
    <div>
      <h1>${esc(t(lang, "market.title"))}</h1>
      <p class="sub">${esc(t(lang, "market.collector_sub"))}</p>
    </div>
    <span class="chip chip--review">${esc(t(lang, "common.demo"))}</span>
  </div>`);
  nodes.push(demoBanner(lang));

  nodes.push(`<section class="section" aria-labelledby="publish-head">
    <div class="section-head">
      <h2 id="publish-head">${esc(t(lang, "market.publish_title"))}</h2>
      <p class="sub">${esc(t(lang, "market.publish_body"))}</p>
    </div>
    ${publishable.length
      ? `<div class="market-grid">${publishable.map((row) => publishCard(row, lang)).join("")}</div>`
      : `<div class="empty">${iconFn("crates", 24)}<h3>${esc(t(lang, "market.no_lot_items"))}</h3><p>${esc(t(lang, "market.publish_body"))}</p><a class="btn btn--quiet" href="#/crates">${esc(t(lang, "nav.crates"))}</a></div>`}
  </section>`);

  nodes.push(`<section class="section" aria-labelledby="lots-head">
    <div class="section-head">
      <h2 id="lots-head">${esc(t(lang, "market.my_lots"))}</h2>
    </div>
    ${market.lots.length
      ? `<div class="market-list">${market.lots.map((lot) => lotCard(lot, lang)).join("")}</div>`
      : `<div class="empty">${iconFn("inbox", 24)}<h3>${esc(t(lang, "market.no_lots_title"))}</h3><p>${esc(t(lang, "market.no_lots_body"))}</p></div>`}
  </section>`);

  if (market.payments.length) {
    nodes.push(`<section class="section" aria-labelledby="pay-head">
      <div class="section-head">
        <h2 id="pay-head">${esc(t(lang, "market.payment_title"))}</h2>
        <p class="sub">${esc(t(lang, "market.payment_note"))}</p>
      </div>
      <div class="card"><div class="table-wrap"><table>
        <caption class="visually-hidden">${esc(t(lang, "market.payment_title"))}</caption>
        <thead><tr>
          <th>${esc(t(lang, "market.reference"))}</th>
          <th>${esc(t(lang, "market.pickup_title"))}</th>
          <th class="num">${esc(t(lang, "market.final"))}</th>
          <th>${esc(t(lang, "admin.created"))}</th>
        </tr></thead>
        <tbody>${market.payments
          .map(
            (payment) => `<tr>
              <td>${esc(payment.reference)}</td>
              <td>#${esc(payment.pickup_id)}</td>
              <td class="num">${esc(money(payment.final_amount, lang))}</td>
              <td>${esc(fmtDateTime(payment.recorded_at, lang))}</td>
            </tr>`,
          )
          .join("")}</tbody>
      </table></div>
      <p class="tiny muted" style="margin-top:var(--space-xs)">${esc(t(lang, "market.demo_note"))}</p></div>
    </section>`);
  }

  return el(`<div>${nodes.join("")}</div>`);
}

/* ------------------------------------------------------------------ */
/* recycler                                                            */
/* ------------------------------------------------------------------ */

function recyclerLotCard(lot, lang, canBid) {
  const category = lot.category;
  const key = tint(category);
  const myBid = lot.my_bid;
  const heading = myBid ? t(lang, "market.update_bid") : t(lang, "market.place_bid");
  const form = canBid
    ? `<details class="disclosure" ${myBid ? "" : "open"}>
        <summary>${esc(heading)}</summary>
        <form class="bid-form" data-bid data-lot="${lot.id}">
          <div class="field">
            <label for="price-${lot.id}">${esc(t(lang, "market.price_per_kg"))}</label>
            <input class="input" id="price-${lot.id}" name="price_per_unit" type="number" inputmode="decimal" min="0.01" step="0.01" value="${myBid ? esc(myBid.price_per_unit) : ""}" required>
          </div>
          <div class="field">
            <label for="pickup-${lot.id}">${esc(t(lang, "market.pickup_date"))}</label>
            <input class="input" id="pickup-${lot.id}" name="proposed_pickup_at" type="datetime-local">
          </div>
          <div class="field">
            <label for="conditions-${lot.id}">${esc(t(lang, "market.conditions"))}</label>
            <input class="input" id="conditions-${lot.id}" name="conditions" maxlength="280" value="${myBid && myBid.conditions ? esc(myBid.conditions) : ""}">
          </div>
          <button class="btn btn--primary" type="submit">${iconFn("rupee", 18)}${esc(heading)}</button>
          <p class="help help--error" data-error role="alert"></p>
        </form>
      </details>`
    : "";

  const bidState = myBid
    ? `<div class="market-sub">
        <h4>${esc(t(lang, "market.my_bid"))} · ${statusChip(myBid.status, lang)}</h4>
        <div class="report-line"><span>${esc(t(lang, "market.price_per_kg"))}</span><b>${esc(money(myBid.price_per_unit, lang))}</b></div>
        <div class="report-line"><span>${esc(t(lang, "market.total_estimate"))}</span><b>${esc(money(myBid.estimated_total, lang))}</b></div>
        ${myBid.status === "active" ? `<button class="btn btn--quiet btn--small" type="button" data-withdraw="${lot.id}">${esc(t(lang, "market.withdraw"))}</button>` : ""}
      </div>`
    : "";

  return `<article class="card market-lot tint--${esc(key)}" data-lot="${lot.id}">
    <div class="market-lot__head">
      <div>
        <p class="market-lot__code">${esc(lot.code)}</p>
        <h3>${esc(categoryName(category, lang))}</h3>
        <p class="market-meta">
          <span>${esc(fmtKg(lot.estimated_weight_kg, lang))}</span>
          <span>${esc(t(lang, "market.lot_items", { n: lot.estimated_units }))}</span>
          <span>${esc(t(lang, "market.collector"))}: ${esc(lot.collector.display_name || "")}</span>
          <span>${esc(t(lang, "market.bids_count", { n: lot.active_bid_count }))}</span>
        </p>
      </div>
      ${statusChip(lot.status, lang)}
    </div>
    ${lot.description ? `<p class="small muted">${esc(lot.description)}</p>` : ""}
    ${bidState}
    ${form}
  </article>`;
}

function recyclerPickupCard(pickup, lang) {
  const category = pickup.category;
  const canVerify = pickup.status === "collected";
  const canPay = pickup.status === "quality_verified";
  const verifyForm = canVerify
    ? `<details class="disclosure" open>
        <summary>${esc(t(lang, "market.verify_title"))}</summary>
        <form class="bid-form" data-verify data-pickup="${pickup.id}">
          <label class="check">
            <input type="checkbox" name="category_matches" checked>
            <span>${esc(t(lang, "market.category_matches"))}</span>
          </label>
          <div class="field">
            <label for="purity-${pickup.id}">${esc(t(lang, "market.purity"))} (%)</label>
            <input class="input" id="purity-${pickup.id}" name="purity_percent" type="number" inputmode="decimal" min="0" max="100" step="0.1" value="95" required>
          </div>
          <div class="field">
            <label for="factor-${pickup.id}">${esc(t(lang, "market.adjustment"))}</label>
            <select class="input" id="factor-${pickup.id}" name="adjustment_factor">
              <option value="1">100%</option>
              <option value="0.9">90%</option>
              <option value="0.8">80%</option>
              <option value="0.7">70%</option>
              <option value="0.5">50%</option>
            </select>
          </div>
          <div class="field">
            <label for="contam-${pickup.id}">${esc(t(lang, "market.contamination"))}</label>
            <input class="input" id="contam-${pickup.id}" name="contamination_notes" maxlength="500">
          </div>
          <button class="btn btn--primary" type="submit">${iconFn("check", 18)}${esc(t(lang, "market.verify_action"))}</button>
          <p class="help help--error" data-error role="alert"></p>
        </form>
      </details>`
    : "";

  const payAction = canPay
    ? `<div class="market-actions">
        <button class="btn btn--primary" type="button" data-pay="${pickup.id}">${iconFn("rupee", 18)}${esc(t(lang, "market.pay_action"))}</button>
        ${errorLine()}
      </div>`
    : "";

  return `<article class="card market-lot" data-pickup-card="${pickup.id}">
    <div class="market-lot__head">
      <div>
        <p class="market-lot__code">${esc(pickup.lot_code || "")}</p>
        <h3>${esc(category ? categoryName(category, lang) : pickup.lot_title || "")}</h3>
        <p class="market-meta">
          <span>${esc(t(lang, "market.collector"))}: ${esc(pickup.collector.display_name || "")}</span>
          <span>${esc(t(lang, "market.actual_weight"))}: ${pickup.actual_weight_kg != null ? esc(fmtKg(pickup.actual_weight_kg, lang)) : esc(t(lang, "common.none"))}</span>
        </p>
      </div>
      ${statusChip(pickup.status, lang)}
    </div>
    <div class="report-line"><span>${esc(t(lang, "market.agreed"))}</span><b>${esc(money(pickup.agreed_amount, lang))}</b></div>
    ${pickup.status === "scheduled" ? `<p class="small muted">${esc(t(lang, "market.awaiting_handover"))}</p>` : ""}
    ${pickup.inspection
      ? `<div class="report-line"><span>${esc(t(lang, "market.purity"))}</span><b>${esc(`${pickup.inspection.purity_percent}%`)}</b></div>
         <div class="report-line"><span>${esc(t(lang, "market.final"))}</span><b>${esc(money(pickup.inspection.adjusted_amount, lang))}</b></div>`
      : ""}
    ${verifyForm}
    ${payAction}
    ${paymentPanel(pickup.payment, lang)}
  </article>`;
}

function recyclerView(ctx, market) {
  const { lang } = ctx;
  const nodes = [];

  nodes.push(`<div class="page-head">
    <div>
      <h1>${esc(t(lang, "market.title"))}</h1>
      <p class="sub">${esc(t(lang, "market.recycler_sub"))}</p>
    </div>
    <span class="chip chip--review">${esc(t(lang, "common.demo"))}</span>
  </div>`);
  nodes.push(demoBanner(lang));

  if (!market.can_bid) {
    nodes.push(`<div class="banner banner--caution" role="status">
      ${iconFn("clock", 20)}
      <span><strong>${esc(t(lang, "market.bidding_locked"))}</strong><br>${esc(
        t(lang, "market.bidding_locked_body", {
          status: t(lang, `recycler.${market.recycler.verification_status}`),
        }),
      )}</span>
    </div>`);
  }

  nodes.push(`<section class="section" aria-labelledby="open-head">
    <div class="section-head">
      <h2 id="open-head">${esc(t(lang, "market.open_lots"))}</h2>
    </div>
    ${market.open_lots.length
      ? `<div class="market-list">${market.open_lots.map((lot) => recyclerLotCard(lot, lang, market.can_bid)).join("")}</div>`
      : `<div class="empty">${iconFn("inbox", 24)}<h3>${esc(t(lang, "market.no_open_lots"))}</h3><p>${esc(t(lang, "market.no_open_lots_body"))}</p></div>`}
  </section>`);

  nodes.push(`<section class="section" aria-labelledby="my-bids-head">
    <div class="section-head">
      <h2 id="my-bids-head">${esc(t(lang, "market.my_bid"))}</h2>
    </div>
    ${market.my_bids.length
      ? `<div class="card"><div class="table-wrap"><table>
          <caption class="visually-hidden">${esc(t(lang, "market.my_bid"))}</caption>
          <thead><tr>
            <th>${esc(t(lang, "market.code"))}</th>
            <th class="num">${esc(t(lang, "market.price_per_kg"))}</th>
            <th class="num">${esc(t(lang, "market.total_estimate"))}</th>
            <th>${esc(t(lang, "crates.status"))}</th>
            <th>${esc(t(lang, "market.submitted"))}</th>
          </tr></thead>
          <tbody>${market.my_bids
            .map(
              (bid) => `<tr>
                <td>${esc(bid.lot ? bid.lot.code : "")}</td>
                <td class="num">${esc(money(bid.price_per_unit, lang))}</td>
                <td class="num">${esc(money(bid.estimated_total, lang))}</td>
                <td>${statusChip(bid.status, lang)}</td>
                <td>${esc(fmtDateTime(bid.submitted_at, lang))}</td>
              </tr>`,
            )
            .join("")}</tbody>
        </table></div></div>`
      : `<div class="empty">${iconFn("rupee", 24)}<p>${esc(t(lang, "market.no_bids_mine"))}</p></div>`}
  </section>`);

  nodes.push(`<section class="section" aria-labelledby="pickups-head">
    <div class="section-head">
      <h2 id="pickups-head">${esc(t(lang, "market.pickups_title"))}</h2>
    </div>
    ${market.pickups.length
      ? `<div class="market-list">${market.pickups.map((pickup) => recyclerPickupCard(pickup, lang)).join("")}</div>`
      : `<div class="empty">${iconFn("clock", 24)}<p>${esc(t(lang, "market.no_pickups"))}</p></div>`}
  </section>`);

  if (market.payments.length) {
    nodes.push(`<section class="section" aria-labelledby="rpay-head">
      <div class="section-head">
        <h2 id="rpay-head">${esc(t(lang, "market.payment_title"))}</h2>
        <p class="sub">${esc(t(lang, "market.payment_note"))}</p>
      </div>
      <div class="market-list">${market.payments.map((payment) => `<div class="card">${paymentPanel(payment, lang)}</div>`).join("")}</div>
    </section>`);
  }

  return el(`<div>${nodes.join("")}</div>`);
}

/* ------------------------------------------------------------------ */
/* actions                                                             */
/* ------------------------------------------------------------------ */

function wireCollector(node, ctx) {
  const { lang } = ctx;

  node.querySelectorAll("[data-publish]").forEach((button) => {
    button.addEventListener("click", async () => {
      const card = button.closest("[data-category]");
      const error = card ? card.querySelector("[data-error]") : null;
      setBusy(button, true, t(lang, "common.loading"));
      try {
        await api.publishLot({ category_key: button.dataset.publish });
        reload(ctx);
      } catch (err) {
        setBusy(button, false);
        if (error) error.textContent = errorMessage(lang, err);
      }
    });
  });

  node.querySelectorAll("[data-accept]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!window.confirm(t(lang, "market.accept_confirm"))) return;
      const error = button.closest(".market-sub")?.querySelector("[data-error]");
      setBusy(button, true, t(lang, "common.loading"));
      try {
        await api.acceptBid(Number(button.dataset.lot), Number(button.dataset.accept));
        reload(ctx);
      } catch (err) {
        setBusy(button, false);
        if (error) error.textContent = errorMessage(lang, err);
      }
    });
  });

  node.querySelectorAll("[data-cancel]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!window.confirm(t(lang, "market.cancel_confirm"))) return;
      setBusy(button, true, t(lang, "common.loading"));
      try {
        await api.cancelLot(Number(button.dataset.cancel));
        reload(ctx);
      } catch (err) {
        setBusy(button, false);
        window.alert(errorMessage(lang, err));
      }
    });
  });

  node.querySelectorAll("[data-collect]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const error = form.querySelector("[data-error]");
      const weight = Number(form.elements.actual_weight.value);
      if (!Number.isFinite(weight) || weight <= 0 || weight > 500) {
        if (error) error.textContent = t(lang, "scan.weight_error");
        return;
      }
      const button = form.querySelector("button[type=submit]");
      setBusy(button, true, t(lang, "common.loading"));
      try {
        const body = { actual_weight_kg: weight };
        const note = form.elements.note.value.trim();
        if (note) body.note = note;
        await api.markCollected(Number(form.dataset.pickup), body);
        reload(ctx);
      } catch (err) {
        setBusy(button, false);
        if (error) error.textContent = errorMessage(lang, err);
      }
    });
  });
}

function wireRecycler(node, ctx) {
  const { lang } = ctx;

  node.querySelectorAll("[data-bid]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const error = form.querySelector("[data-error]");
      const price = Number(form.elements.price_per_unit.value);
      if (!Number.isFinite(price) || price <= 0) {
        if (error) error.textContent = t(lang, "market.price_per_kg");
        return;
      }
      const button = form.querySelector("button[type=submit]");
      setBusy(button, true, t(lang, "common.loading"));
      try {
        const body = { price_per_unit: price };
        const conditions = form.elements.conditions.value.trim();
        if (conditions) body.conditions = conditions;
        const when = form.elements.proposed_pickup_at.value;
        if (when) body.proposed_pickup_at = new Date(when).toISOString();
        await api.placeBid(Number(form.dataset.lot), body);
        reload(ctx);
      } catch (err) {
        setBusy(button, false);
        if (error) error.textContent = errorMessage(lang, err);
      }
    });
  });

  node.querySelectorAll("[data-withdraw]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!window.confirm(t(lang, "market.withdraw_confirm"))) return;
      setBusy(button, true, t(lang, "common.loading"));
      try {
        await api.withdrawBid(Number(button.dataset.withdraw));
        reload(ctx);
      } catch (err) {
        setBusy(button, false);
        window.alert(errorMessage(lang, err));
      }
    });
  });

  node.querySelectorAll("[data-verify]").forEach((form) => {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const error = form.querySelector("[data-error]");
      const purity = Number(form.elements.purity_percent.value);
      if (!Number.isFinite(purity) || purity < 0 || purity > 100) {
        if (error) error.textContent = t(lang, "market.purity");
        return;
      }
      const button = form.querySelector("button[type=submit]");
      setBusy(button, true, t(lang, "common.loading"));
      try {
        const body = {
          category_matches: form.elements.category_matches.checked,
          purity_percent: purity,
          adjustment_factor: Number(form.elements.adjustment_factor.value),
        };
        const notes = form.elements.contamination_notes.value.trim();
        if (notes) body.contamination_notes = notes;
        await api.verifyPickup(Number(form.dataset.pickup), body);
        reload(ctx);
      } catch (err) {
        setBusy(button, false);
        if (error) error.textContent = errorMessage(lang, err);
      }
    });
  });

  node.querySelectorAll("[data-pay]").forEach((button) => {
    button.addEventListener("click", async () => {
      if (!window.confirm(t(lang, "market.pay_confirm"))) return;
      const error = button.closest(".market-actions")?.querySelector("[data-error]");
      setBusy(button, true, t(lang, "common.loading"));
      try {
        await api.payPickup(Number(button.dataset.pay));
        reload(ctx);
      } catch (err) {
        setBusy(button, false);
        if (error) error.textContent = errorMessage(lang, err);
      }
    });
  });
}

/* ------------------------------------------------------------------ */
/* entry                                                               */
/* ------------------------------------------------------------------ */

export async function view(ctx) {
  const { lang, user } = ctx;
  if (user.role === "recycler") {
    const market = await api.recyclerMarket();
    const node = recyclerView(ctx, market);
    wireRecycler(node, ctx);
    return node;
  }
  const market = await api.collectorMarket();
  const node = collectorView(ctx, market);
  wireCollector(node, ctx);
  return node;
}
