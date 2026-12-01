/** Scan flow: photo -> labelled result -> safety guidance -> crate confirmation. */

import { api, ApiError } from "../api.js";
import {
  el,
  esc,
  fmtPercent,
  setBusy,
  skeleton,
  sourceChip,
  statusChip,
} from "../dom.js";
import { icon as iconFn, categoryIcon } from "../icons.js";
import { categoryGuidance, categoryName, t, warningText } from "../i18n.js";
import { speak } from "../voice.js";

let categoryCache = null;
let rememberedMode = "component";

async function loadCategories() {
  if (!categoryCache) categoryCache = await api.categories();
  return categoryCache;
}

function colorName(lang, category) {
  const key = `color.${category.color_name}`;
  const label = t(lang, key);
  return label === key ? category.color_name : label;
}

function crateLabel(lang, category) {
  return `${t(lang, "scan.crate_label", { n: category.crate_number })} · ${colorName(lang, category)}`;
}

function reviewReason(scan, lang) {
  if (!scan.review_reason) return "";
  const key = `reasons.${scan.review_reason}`;
  const text = t(lang, key);
  return text === key ? scan.review_reason : text;
}

function scanError(lang, error) {
  if (error instanceof ApiError) {
    if (error.status === 0) return t(lang, "scan.offline");
    if (error.status === 413) return t(lang, "scan.too_large");
    if (error.status === 422) return t(lang, "scan.invalid_image");
    if (error.status === 409) return t(lang, "scan.already_handled");
    if (typeof error.detail === "string") return error.detail;
  }
  return t(lang, "scan.scan_error");
}

function speakScan(scan, category, lang) {
  const parts = [];
  if (category) parts.push(categoryName(category, lang));
  else if (scan.predicted_label) parts.push(scan.predicted_label);
  if (category) parts.push(`${crateLabel(lang, category)}. ${categoryGuidance(category, lang)}`);
  for (const key of scan.warnings || []) {
    const warning = warningText(lang, key);
    if (!warning.body.startsWith("warnings.")) parts.push(warning.body);
  }
  if (parts.length) speak(parts.join(". "), lang);
}

function warningsHtml(scan, lang) {
  return (scan.warnings || [])
    .map((key) => {
      const warning = warningText(lang, key);
      const danger = key.startsWith("battery");
      return `<div class="banner ${danger ? "banner--danger" : "banner--caution"}" role="status">
        ${iconFn("alert", 20)}
        <span><strong>${esc(warning.title)}</strong><br>${esc(warning.body)}</span>
      </div>`;
    })
    .join("");
}

/* ------------------------------------------------------------------ */
/* capture screen                                                      */
/* ------------------------------------------------------------------ */

function captureScreen(ctx, categories) {
  const { lang } = ctx;
  const node = el(`
    <div>
      <div class="page-head">
        <div>
          <h1>${esc(t(lang, "scan.title"))}</h1>
          <p class="sub">${esc(t(lang, "scan.sub"))}</p>
        </div>
      </div>

      <div class="scan-grid">
        <section class="capture" aria-labelledby="capture-title">
          <h2 id="capture-title" class="visually-hidden">${esc(t(lang, "scan.title"))}</h2>
          <fieldset class="seg" data-mode>
            <legend>${esc(t(lang, "scan.mode_legend"))}</legend>
            <input type="radio" name="mode" id="mode-component" value="component" ${rememberedMode === "component" ? "checked" : ""}>
            <label for="mode-component">${iconFn("board", 18)}${esc(t(lang, "scan.mode_component"))}</label>
            <input type="radio" name="mode" id="mode-whole" value="whole_device" ${rememberedMode === "whole_device" ? "checked" : ""}>
            <label for="mode-whole">${iconFn("crates", 18)}${esc(t(lang, "scan.mode_whole"))}</label>
          </fieldset>
          <p class="small muted" data-mode-hint></p>

          <div class="capture__drop" data-drop>
            ${iconFn("camera_off", 34)}
            <p class="small"><b>${esc(t(lang, "scan.capture_hint"))}</b></p>
            <div class="capture__actions">
              <button class="btn btn--primary" type="button" data-take>${iconFn("scan", 20)}${esc(t(lang, "scan.take_photo"))}</button>
              <button class="btn btn--quiet" type="button" data-pick>${iconFn("gallery", 20)}${esc(t(lang, "scan.choose_photo"))}</button>
            </div>
            <input type="file" accept="image/*" capture="environment" hidden data-file-camera>
            <input type="file" accept="image/*" hidden data-file-gallery>
          </div>

          <div data-preview hidden></div>

          <ul class="scan-tips">
            <li>${esc(t(lang, "scan.tip_1"))}</li>
            <li>${esc(t(lang, "scan.tip_2"))}</li>
            <li>${esc(t(lang, "scan.tip_3"))}</li>
          </ul>
        </section>

        <section aria-labelledby="result-title" data-result-region>
          <h2 id="result-title" class="visually-hidden">${esc(t(lang, "scan.result_title"))}</h2>
          <div class="empty">
            ${iconFn("scan", 24)}
            <h3>${esc(t(lang, "scan.start_title"))}</h3>
            <p>${esc(t(lang, "scan.start_body"))}</p>
          </div>
        </section>
      </div>
    </div>
  `);

  const region = node.querySelector("[data-result-region]");
  const hint = node.querySelector("[data-mode-hint]");
  const drop = node.querySelector("[data-drop]");
  const preview = node.querySelector("[data-preview]");
  const camera = node.querySelector("[data-file-camera]");
  const gallery = node.querySelector("[data-file-gallery]");
  let previewUrl = null;
  let currentFile = null;

  function updateHint() {
    const mode = node.querySelector("input[name=mode]:checked").value;
    hint.textContent = t(lang, mode === "whole_device" ? "scan.mode_hint_whole" : "scan.mode_hint_component");
  }
  updateHint();

  node.querySelectorAll("input[name=mode]").forEach((input) => {
    input.addEventListener("change", () => {
      rememberedMode = input.value;
      updateHint();
    });
  });

  node.querySelector("[data-take]").addEventListener("click", () => camera.click());
  node.querySelector("[data-pick]").addEventListener("click", () => gallery.click());

  function onFile(input) {
    const file = input.files && input.files[0];
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      region.replaceChildren(el(`<div class="banner banner--danger" role="alert">${iconFn("alert", 20)}<span>${esc(t(lang, "scan.invalid_image"))}</span></div>`));
      return;
    }
    currentFile = file;
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    previewUrl = URL.createObjectURL(file);
    drop.hidden = true;
    preview.hidden = false;
    preview.replaceChildren(
      el(`<div class="capture">
        <div class="capture__preview"><img src="${previewUrl}" alt="${esc(t(lang, "scan.image_alt"))}"></div>
        <div class="capture__actions">
          <button class="btn btn--primary" type="button" data-scan>${iconFn("scan", 20)}${esc(t(lang, "scan.analyse"))}</button>
          <button class="btn btn--quiet" type="button" data-retake>${iconFn("refresh", 18)}${esc(t(lang, "scan.retake"))}</button>
        </div>
      </div>`),
    );
    preview.querySelector("[data-retake]").addEventListener("click", reset);
    preview.querySelector("[data-scan]").addEventListener("click", () => upload(currentFile));
    input.value = "";
  }

  function reset() {
    currentFile = null;
    if (previewUrl) {
      URL.revokeObjectURL(previewUrl);
      previewUrl = null;
    }
    preview.hidden = true;
    preview.replaceChildren();
    drop.hidden = false;
  }

  camera.addEventListener("change", () => onFile(camera));
  gallery.addEventListener("change", () => onFile(gallery));

  async function upload(file) {
    const mode = node.querySelector("input[name=mode]:checked").value;
    region.replaceChildren(el(`<div class="card">${skeleton(lang, 3).outerHTML}<p class="small muted">${esc(t(lang, "scan.reading"))}</p></div>`));
    try {
      const scan = await api.uploadScan(file, mode);
      paintResult(region, ctx, scan, categories, { imageUrl: previewUrl });
    } catch (error) {
      if (error instanceof ApiError && error.status === 409 && error.scanId) {
        region.replaceChildren(
          el(`<div class="empty" role="alert">
            ${iconFn("alert", 24)}
            <h3>${esc(t(lang, "scan.duplicate"))}</h3>
            <p>${esc(t(lang, "scan.duplicate_body"))}</p>
            <button class="btn btn--quiet" type="button">${esc(t(lang, "scan.open_earlier"))}</button>
          </div>`),
        );
        region.querySelector("button").addEventListener("click", async () => {
          region.replaceChildren(el(`<div class="card">${skeleton(lang, 3).outerHTML}</div>`));
          try {
            const existing = await api.scan(error.scanId);
            paintResult(region, ctx, existing, categories, { fromQueue: true });
          } catch (inner) {
            region.replaceChildren(el(`<div class="banner banner--danger" role="alert">${iconFn("alert", 20)}<span>${esc(scanError(lang, inner))}</span></div>`));
          }
        });
        return;
      }
      region.replaceChildren(
        el(`<div class="empty" role="alert">
          ${iconFn("alert", 24)}
          <h3>${esc(t(lang, "scan.scan_error"))}</h3>
          <p>${esc(scanError(lang, error))}</p>
          <button class="btn btn--quiet" type="button">${esc(t(lang, "common.retry"))}</button>
        </div>`),
      );
      region.querySelector("button").addEventListener("click", () => upload(file));
    }
  }

  return node;
}

/* ------------------------------------------------------------------ */
/* result                                                              */
/* ------------------------------------------------------------------ */

function resultHtml(ctx, scan, categories, opts) {
  const { lang } = ctx;
  const category = scan.predicted;
  const whole = scan.mode === "whole_device";
  const actionable = scan.status === "pending_review" || scan.status === "review";
  const reviewNeeded = Boolean(scan.needs_review) || scan.status === "review" || scan.decision === "needs_review";
  const crateCategories = categories.filter((c) => c.crate_number && !c.review_required);
  const predKey = category && crateCategories.some((c) => c.key === category.key) ? category.key : "";
  const tint = category ? category.key : "unknown";
  const title = category ? categoryName(category, lang) : scan.predicted_label || t(lang, "category.unknown");
  const media = opts.imageUrl
    ? `<div class="result__media"><img src="${opts.imageUrl}" alt="${esc(t(lang, "scan.image_alt"))}"></div>`
    : "";

  const crateRow = category && category.crate_number
    ? `<div class="result__crate tint--${tint}">
        <span class="swatch" style="--t:${esc(category.color_hex)}"></span>
        <b>${esc(crateLabel(lang, category))}</b>
      </div>`
    : "";

  const reviewBanner = reviewNeeded
    ? `<div class="banner banner--review" role="status">
        ${iconFn("inbox", 20)}
        <span><strong>${esc(t(lang, "scan.review_badge"))}</strong><br>${esc(reviewReason(scan, lang) || t(lang, "scan.manual_note"))}</span>
      </div>`
    : "";

  const wholeBanner = whole
    ? `<div class="banner banner--caution" role="status">
        ${iconFn("crates", 20)}
        <span>${esc(t(lang, "scan.whole_review_note"))}</span>
      </div>`
    : "";

  const options = crateCategories
    .map(
      (c) =>
        `<option value="${esc(c.key)}" ${c.key === predKey ? "selected" : ""}>${esc(
          t(lang, "scan.crate_label", { n: c.crate_number }),
        )} — ${esc(categoryName(c, lang))}</option>`,
    )
    .join("");

  const form = actionable && !whole ? `<form class="confirm-form" novalidate>
        <div class="field">
          <label for="confirm-cat">${esc(t(lang, "scan.choose_category"))}</label>
          <select class="input" id="confirm-cat" name="category_key">
            ${predKey ? "" : `<option value="">${esc(t(lang, "scan.category_error"))}</option>`}
            ${options}
          </select>
        </div>
        <details class="disclosure">
          <summary>${esc(t(lang, "scan.weight_toggle"))}</summary>
          <div class="weight-grid">
            <div class="field">
              <label for="confirm-weight">${esc(t(lang, "scan.weight_label"))}</label>
              <input class="input" id="confirm-weight" name="weight" type="number" inputmode="decimal" min="0.001" max="500" step="0.001" placeholder="0.000">
            </div>
            <div class="field">
              <label for="confirm-source">${esc(t(lang, "scan.weight_source"))}</label>
              <select class="input" id="confirm-source" name="weight_source">
                <option value="manual">${esc(t(lang, "scan.weight_manual"))}</option>
                <option value="scale">${esc(t(lang, "scan.weight_scale"))}</option>
                <option value="demo">${esc(t(lang, "scan.weight_demo"))}</option>
              </select>
            </div>
          </div>
          <p class="help" data-weight-note></p>
        </details>
        <label class="check" data-hazard hidden>
          <input type="checkbox" name="ack">
          <span>${esc(t(lang, "scan.ack_hazard"))}</span>
        </label>
        <button class="btn btn--primary btn--wide" type="submit">${iconFn("check", 20)}${esc(t(lang, "scan.confirm"))}</button>
        <p class="help" data-form-error role="alert"></p>
        <p class="tiny muted">${esc(t(lang, "scan.confirm_note"))}</p>
      </form>`
    : "";

  const formBlock = form
    ? reviewNeeded
      ? `<details class="disclosure" data-manual>
          <summary>${esc(t(lang, "scan.choose_manual"))}</summary>
          ${form}
        </details>`
      : form
    : "";

  const secondary = actionable
    ? `<div class="result__secondary">
        ${!whole && !reviewNeeded ? "" : `<a class="btn btn--quiet" href="#/crates">${esc(t(lang, "nav.crates"))}</a>`}
        ${scan.status === "review" ? "" : `<button class="btn ${reviewNeeded || whole ? "btn--primary" : "btn--quiet"}" type="button" data-review>${iconFn("inbox", 18)}${esc(t(lang, "scan.review_action"))}</button>`}
        <button class="btn btn--danger" type="button" data-reject>${iconFn("trash", 18)}${esc(t(lang, "scan.reject"))}</button>
      </div>`
    : `<div class="result__secondary">
        <a class="btn btn--primary" href="#/scan">${iconFn("scan", 18)}${esc(t(lang, "scan.next"))}</a>
        <a class="btn btn--quiet" href="#/crates">${esc(t(lang, "scan.view_crates"))}</a>
      </div>`;

  const statusBanner = !actionable
    ? `<div class="banner banner--info" role="status">
        ${iconFn("shield", 20)}
        <span>${escapeHtmlStatus(scan.status, lang)}${scan.confirmed_category ? ` — ${esc(categoryName(scan.confirmed_category, lang))}` : ""}</span>
      </div>`
    : "";

  return `<div class="card result">
    <div class="source-line">
      ${sourceChip(scan, lang)}
      ${statusChip(scan.status, lang)}
      ${scan.confidence != null ? `<span class="confidence">${esc(t(lang, "scan.confidence"))} ${esc(fmtPercent(scan.confidence))}</span>` : ""}
      <button class="btn btn--quiet btn--small" type="button" data-listen>${iconFn("speaker", 16)}${esc(t(lang, "scan.listen"))}</button>
    </div>
    ${media}
    <div class="result__head">
      <div class="result__icon tint--${tint}">${category ? categoryIcon(category, 32) : iconFn(whole ? "crates" : "question", 32)}</div>
      <div>
        <h2 class="result__title">${esc(title)}</h2>
        ${scan.item_description && lang === "en" ? `<p class="result__sub">${esc(scan.item_description)}</p>` : ""}
      </div>
    </div>
    ${statusBanner}
    ${reviewBanner}
    ${wholeBanner}
    ${warningsHtml(scan, lang)}
    ${crateRow}
    ${category ? `<div><p class="field-label">${esc(t(lang, "scan.guidance_title"))}</p><p class="guidance">${esc(categoryGuidance(category, lang))}</p></div>` : ""}
    ${formBlock}
    ${secondary}
    ${scan.disclaimer ? `<p class="tiny muted">${esc(scan.disclaimer)}</p>` : ""}
  </div>`;
}

function escapeHtmlStatus(status, lang) {
  const key = `status.${status}`;
  const text = t(lang, key);
  return esc(text === key ? status : text);
}

function paintResult(container, ctx, scan, categories, opts = {}) {
  const { lang } = ctx;
  container.replaceChildren(el(resultHtml(ctx, scan, categories, opts)));
  const card = container.firstElementChild;

  card.querySelector("[data-listen]").addEventListener("click", () => {
    speakScan(scan, scan.predicted, lang);
  });

  const reviewButton = card.querySelector("[data-review]");
  if (reviewButton) {
    reviewButton.addEventListener("click", async () => {
      const errorLine = card.querySelector("[data-form-error]");
      setBusy(reviewButton, true, t(lang, "common.loading"));
      try {
        const updated = await api.reviewScan(scan.id);
        paintReviewed(container, ctx, updated, opts);
      } catch (error) {
        setBusy(reviewButton, false);
        if (errorLine) errorLine.textContent = scanError(lang, error);
      }
    });
  }

  const rejectButton = card.querySelector("[data-reject]");
  if (rejectButton) {
    rejectButton.addEventListener("click", async () => {
      if (!window.confirm(t(lang, "scan.discard_confirm"))) return;
      setBusy(rejectButton, true, t(lang, "common.loading"));
      try {
        const updated = await api.rejectScan(scan.id);
        paintDiscarded(container, ctx, updated);
      } catch (error) {
        setBusy(rejectButton, false);
        const errorLine = card.querySelector("[data-form-error]");
        if (errorLine) errorLine.textContent = scanError(lang, error);
      }
    });
  }

  const form = card.querySelector(".confirm-form");
  if (!form) {
    if (scan.status === "pending_review" || scan.status === "review") speakScan(scan, scan.predicted, lang);
    return;
  }

  const select = form.querySelector("select[name=category_key]");
  const hazard = form.querySelector("[data-hazard]");
  const weightDetails = form.querySelector("details");
  const weightInput = form.querySelector("input[name=weight]");
  const sourceSelect = form.querySelector("select[name=weight_source]");
  const weightNote = form.querySelector("[data-weight-note]");
  const errorLine = form.querySelector("[data-form-error]");

  function syncCategory() {
    const category = categories.find((c) => c.key === select.value);
    if (hazard) hazard.hidden = !(category && category.hazard_level === "hazard");
  }
  select.addEventListener("change", syncCategory);
  syncCategory();

  weightDetails.addEventListener("toggle", () => {
    if (weightDetails.open) weightInput.focus();
  });

  sourceSelect.addEventListener("change", () => {
    weightNote.textContent = sourceSelect.value === "demo" ? t(lang, "scan.weight_demo_note") : "";
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    errorLine.textContent = "";
    const category = categories.find((c) => c.key === select.value);
    if (!category) {
      errorLine.textContent = t(lang, "scan.category_error");
      select.focus();
      return;
    }
    const ack = form.querySelector("input[name=ack]");
    if (category.hazard_level === "hazard" && (!ack || !ack.checked)) {
      errorLine.textContent = t(lang, "scan.hazard_ack_error");
      if (ack) ack.focus();
      return;
    }
    const wantsWeight = weightDetails.open;
    let weightKg = null;
    if (wantsWeight) {
      const value = Number(weightInput.value);
      if (!Number.isFinite(value) || value <= 0 || value > 500) {
        errorLine.textContent = t(lang, "scan.weight_error");
        weightInput.focus();
        return;
      }
      weightKg = value;
    }
    const submit = form.querySelector("button[type=submit]");
    setBusy(submit, true, t(lang, "common.loading"));
    try {
      const body = { category_key: category.key, acknowledge_hazard: Boolean(ack && ack.checked) };
      if (weightKg !== null) {
        body.weight_kg = weightKg;
        body.weight_source = sourceSelect.value;
      }
      const result = await api.confirmScan(scan.id, body);
      paintSuccess(container, ctx, result, opts);
    } catch (error) {
      setBusy(submit, false);
      errorLine.textContent = scanError(lang, error);
    }
  });

  if (scan.status === "pending_review" || scan.status === "review") speakScan(scan, scan.predicted, lang);
}

function paintSuccess(container, ctx, result, opts = {}) {
  const { lang } = ctx;
  const category = result.crate.category;
  const scan = result.scan;
  const weightLine = result.item.weight_kg
    ? `<p class="small">${esc(t(lang, "crates.weight"))}: ${esc(`${result.item.weight_kg} kg`)} (${esc(result.item.weight_source)})</p>`
    : `<p class="small muted">${esc(t(lang, "common.not_weighed"))}</p>`;
  container.replaceChildren(
    el(`<div class="card success-panel">
      <div class="success-panel__head">
        ${iconFn("check", 28)}
        <h2>${esc(t(lang, "scan.added_title", { crate: t(lang, "scan.crate_label", { n: category.crate_number }) }))}</h2>
      </div>
      <p class="small">${esc(t(lang, "scan.added_body"))}</p>
      ${result.corrected ? `<div class="banner banner--info">${iconFn("inbox", 20)}<span>${esc(t(lang, "scan.corrected_note"))}</span></div>` : ""}
      <div class="result__crate tint--${esc(category.key)}">
        <span class="swatch" style="--t:${esc(category.color_hex)}"></span>
        <b>${esc(categoryName(category, lang))}</b>
        <span>${esc(crateLabel(lang, category))}</span>
      </div>
      ${weightLine}
      <div class="result__secondary">
        <a class="btn btn--primary" href="#/scan">${iconFn("scan", 18)}${esc(t(lang, "scan.next"))}</a>
        <a class="btn btn--quiet" href="#/crates">${esc(t(lang, "scan.view_crates"))}</a>
        ${opts.fromQueue ? `<a class="btn btn--quiet" href="#/crates">${esc(t(lang, "scan.back_review"))}</a>` : ""}
      </div>
    </div>`),
  );
  speak(t(lang, "scan.added_title", { crate: t(lang, "scan.crate_label", { n: category.crate_number }) }), lang);
  void scan;
}

function paintReviewed(container, ctx, scan, opts = {}) {
  const { lang } = ctx;
  container.replaceChildren(
    el(`<div class="card success-panel">
      <div class="success-panel__head">
        ${iconFn("inbox", 28)}
        <h2>${esc(t(lang, "scan.review_sent"))}</h2>
      </div>
      <p class="small">${esc(scan.mode === "whole_device" ? t(lang, "scan.whole_review_note") : t(lang, "crates.review_body"))}</p>
      <div class="result__secondary">
        <a class="btn btn--primary" href="#/scan">${iconFn("scan", 18)}${esc(t(lang, "scan.next"))}</a>
        <a class="btn btn--quiet" href="#/crates">${esc(opts.fromQueue ? t(lang, "scan.back_review") : t(lang, "scan.view_crates"))}</a>
      </div>
    </div>`),
  );
}

function paintDiscarded(container, ctx, scan) {
  const { lang } = ctx;
  container.replaceChildren(
    el(`<div class="card success-panel">
      <div class="success-panel__head">
        ${iconFn("trash", 28)}
        <h2>${esc(t(lang, "status.rejected"))}</h2>
      </div>
      <p class="small">${esc(t(lang, "scan.discarded_body"))}</p>
      <div class="result__secondary">
        <a class="btn btn--primary" href="#/scan">${iconFn("scan", 18)}${esc(t(lang, "scan.next"))}</a>
        <a class="btn btn--quiet" href="#/crates">${esc(t(lang, "scan.view_crates"))}</a>
      </div>
    </div>`),
  );
  void scan;
}

/* ------------------------------------------------------------------ */
/* entry                                                               */
/* ------------------------------------------------------------------ */

export async function view(ctx) {
  const { lang } = ctx;
  const categories = await loadCategories();
  const id = ctx.params ? ctx.params.get("id") : null;

  if (id) {
    const scan = await api.scan(Number(id));
    const node = el(`
      <div>
        <div class="page-head">
          <div>
            <h1>${esc(t(lang, "scan.result_title"))}</h1>
            <p class="sub">${esc(scan.predicted_label || (scan.predicted ? categoryName(scan.predicted, lang) : ""))}</p>
          </div>
          <a class="btn btn--quiet" href="#/crates">${iconFn("back", 18)}${esc(t(lang, "scan.back_review"))}</a>
        </div>
        <div data-result-region></div>
      </div>
    `);
    const region = node.querySelector("[data-result-region]");
    paintResult(region, ctx, scan, categories, { fromQueue: true });
    return node;
  }

  return captureScreen(ctx, categories);
}
