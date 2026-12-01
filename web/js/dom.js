/** Small DOM helpers shared by every view. */

import { icon, categoryIcon } from "./icons.js";
import { t, categoryName } from "./i18n.js";

export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => {
    switch (ch) {
      case "&":
        return "&amp;";
      case "<":
        return "&lt;";
      case ">":
        return "&gt;";
      case '"':
        return "&quot;";
      default:
        return "&#39;";
    }
  });
}

export function el(html) {
  const template = document.createElement("template");
  template.innerHTML = html.trim();
  return template.content.firstElementChild;
}

const LOCALES = { en: "en-IN", hi: "hi-IN" };

function locale(lang) {
  return LOCALES[lang] || LOCALES.en;
}

/** SQLite returns naive UTC timestamps; parse them as UTC, not local time. */
export function parseUtc(iso) {
  if (!iso) return null;
  const hasZone = /(?:Z|[+-]\d{2}:?\d{2})$/.test(iso);
  const date = new Date(hasZone ? iso : `${iso}Z`);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function fmtInt(value, lang = "en") {
  try {
    return Number(value || 0).toLocaleString(locale(lang));
  } catch {
    return String(value ?? 0);
  }
}

export function fmtKg(value, lang = "en") {
  if (value === null || value === undefined) return t(lang, "common.not_weighed");
  const n = Number(value);
  if (!Number.isFinite(n)) return t(lang, "common.not_weighed");
  try {
    return `${n.toLocaleString(locale(lang), { maximumFractionDigits: 2 })} kg`;
  } catch {
    return `${n} kg`;
  }
}

export function fmtTime(iso, lang = "en") {
  const date = parseUtc(iso);
  if (!date) return t(lang, "common.none");
  try {
    return date.toLocaleTimeString(locale(lang), { hour: "2-digit", minute: "2-digit" });
  } catch {
    return date.toISOString().slice(11, 16);
  }
}

export function fmtDateTime(iso, lang = "en") {
  const date = parseUtc(iso);
  if (!date) return t(lang, "common.none");
  try {
    return date.toLocaleString(locale(lang), {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return date.toISOString().slice(0, 16).replace("T", " ");
  }
}

export function fmtPercent(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return t("en", "common.none");
  return `${Math.round(n * 100)}%`;
}

/* ---------------- data states ---------------- */

export function skeleton(lang, rows = 3) {
  const bars = Array.from({ length: rows })
    .map(
      (_, i) =>
        `<div class="skeleton__bar ${i === 0 ? "skeleton__bar--tall" : ""} ${i === rows - 1 ? "skeleton__bar--wide" : ""}"></div>`,
    )
    .join("");
  return el(
    `<div class="skeleton" role="status" aria-live="polite"><span class="visually-hidden">${esc(t(lang, "common.loading"))}</span>${bars}</div>`,
  );
}

export function errorPanel({ lang = "en", message, onRetry } = {}) {
  const node = el(`
    <div class="empty" role="alert">
      ${icon("alert", 24)}
      <h3>${esc(t(lang, "common.error_title"))}</h3>
      <p>${esc(message || t(lang, "common.error_body"))}</p>
      <button class="btn btn--quiet" type="button">${icon("refresh", 18)}${esc(t(lang, "common.retry"))}</button>
    </div>
  `);
  node.querySelector("button").addEventListener("click", () => onRetry && onRetry());
  return node;
}

export function emptyPanel({ lang = "en", iconName = "inbox", title, body, actionLabel, onAction } = {}) {
  const action = actionLabel
    ? `<button class="btn btn--quiet" type="button">${esc(actionLabel)}</button>`
    : "";
  const node = el(`
    <div class="empty">
      ${icon(iconName, 24)}
      <h3>${esc(title)}</h3>
      <p>${esc(body)}</p>
      ${action}
    </div>
  `);
  if (actionLabel && onAction) node.querySelector("button").addEventListener("click", onAction);
  return node;
}

/* ---------------- chips ---------------- */

const SCAN_STATUS = new Set(["pending_review", "confirmed", "corrected", "review", "rejected"]);
const ITEM_STATUS = new Set(["available", "reserved", "collected", "disputed"]);
const MARKET_STATUS = new Set([
  "open",
  "sold",
  "cancelled",
  "scheduled",
  "quality_verified",
  "completed",
  "withdrawn",
  "accepted",
  "active",
  "expired",
]);

export function statusChip(status, lang = "en") {
  if (!status) return "";
  const known = SCAN_STATUS.has(status) || ITEM_STATUS.has(status) || MARKET_STATUS.has(status);
  const key = known ? `status.${status}` : null;
  const label = key ? t(lang, key) : status;
  const tone =
    status === "review" || status === "rejected" || status === "cancelled" || status === "expired"
      ? "chip--danger"
      : status === "pending_review" || status === "reserved" || status === "disputed" ||
          status === "scheduled" || status === "collected"
        ? "chip--caution"
        : status === "confirmed" || status === "available" || status === "sold" ||
            status === "completed" || status === "accepted"
          ? "chip--accent"
          : "";
  return `<span class="chip ${tone}">${esc(label)}</span>`;
}

export function categoryChip(category, lang = "en", short = false) {
  if (!category) return "";
  const name = short
    ? t(lang, `category_short.${category.key}`)
    : categoryName(category, lang);
  return `<span class="chip" style="--t:${esc(category.color_hex)}">
    <span class="swatch" style="--t:${esc(category.color_hex)}"></span>${esc(name)}
  </span>`;
}

export function sourceChip(scan, lang = "en") {
  if (!scan) return "";
  if (scan.source === "mock") return `<span class="chip chip--caution">${esc(t(lang, "scan.source_mock"))}</span>`;
  if (scan.source === "manual") return `<span class="chip chip--review">${esc(t(lang, "scan.source_manual"))}</span>`;
  return `<span class="chip">${esc(scan.source)}</span>`;
}

/* ---------------- controls ---------------- */

export function setBusy(button, busy, label) {
  if (!button) return;
  if (busy) {
    button.dataset.label = button.textContent;
    button.setAttribute("aria-busy", "true");
    button.disabled = true;
    if (label) button.textContent = label;
  } else {
    button.removeAttribute("aria-busy");
    button.disabled = false;
    if (button.dataset.label) {
      button.textContent = button.dataset.label;
      delete button.dataset.label;
    }
  }
}

export function statCell(value, label) {
  return `<div class="stat"><b>${esc(value)}</b><span>${esc(label)}</span></div>`;
}

export function crateTile(category, { count = 0, weight = 0, lang = "en", href = "#/crates" } = {}) {
  return `<a class="crate tint--${esc(category.key)}" href="${href}">
    <span class="crate__icon">${categoryIcon(category, 22)}</span>
    <span class="crate__label">${esc(t(lang, `category_short.${category.key}`))}</span>
    <span class="crate__meta"><b>${fmtInt(count, lang)}</b> · <b>${esc(fmtKg(weight, lang))}</b></span>
  </a>`;
}

export function scrollTopAndFocus(target) {
  window.scrollTo({ top: 0, behavior: "instant" in window ? "instant" : "auto" });
  if (target) {
    target.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
  }
}
