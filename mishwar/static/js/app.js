/* Mishwar — small progressive enhancements. Every page also works without JS. */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));

  /* ---------- 1. Confirm before actions that can't be undone ---------- */
  const dlg = $("#confirm-dialog");
  let pending = null;
  document.addEventListener("submit", (e) => {
    const form = e.target;
    if (!form.matches("[data-confirm]") || form.dataset.confirmed === "1") return;
    if (!validate(form)) { e.preventDefault(); return; }
    e.preventDefault();
    pending = form;
    $("#confirm-title").textContent = form.dataset.confirmTitle || "Are you sure?";
    $("#confirm-text").textContent = form.dataset.confirm;
    const ok = $("#confirm-ok");
    ok.textContent = form.dataset.confirmOk || "Yes, continue";
    ok.className = "btn " + (form.dataset.confirmTone || "danger");
    if (dlg.showModal) dlg.showModal(); else if (window.confirm(form.dataset.confirm)) go();
  }, true);
  function go() {
    if (!pending) return;
    pending.dataset.confirmed = "1";
    const f = pending; pending = null;
    if (dlg.open) dlg.close();
    f.submit();
  }
  if (dlg) {
    $("#confirm-ok").addEventListener("click", go);
    $("#confirm-cancel").addEventListener("click", () => { pending = null; dlg.close(); });
  }

  /* ---------- 2. Open a <dialog> from a button ---------- */
  document.addEventListener("click", (e) => {
    const opener = e.target.closest("[data-open]");
    if (opener) {
      const d = document.getElementById(opener.dataset.open);
      if (d) { d.showModal(); const first = d.querySelector("textarea, input:not([type=hidden]), select"); if (first) first.focus(); }
    }
    const closer = e.target.closest("[data-close]");
    if (closer) closer.closest("dialog").close();
    const x = e.target.closest(".flash .x");
    if (x) x.closest(".flash").remove();
  });

  /* ---------- 3. Check forms before they reach the database ---------- */
  function fieldError(input, msg) {
    const wrap = input.closest(".field") || input.parentElement;
    let err = wrap.querySelector(".err");
    if (!msg) { input.classList.remove("invalid"); input.removeAttribute("aria-invalid"); if (err) err.remove(); return; }
    input.classList.add("invalid");
    input.setAttribute("aria-invalid", "true");
    if (!err) { err = document.createElement("small"); err.className = "err"; err.setAttribute("role", "alert"); wrap.appendChild(err); }
    err.textContent = msg;
  }
  function messageFor(input) {
    const v = input.validity;
    const label = (input.dataset.label || (input.closest(".field") && input.closest(".field").querySelector("span") || {}).textContent || "This field").replace("*", "").trim();
    if (v.valueMissing) return input.dataset.msgRequired || `${label} is required.`;
    if (v.patternMismatch) return input.dataset.msg || `${label} is not in the right format.`;
    if (v.typeMismatch) return input.type === "email" ? "Enter an email like name@example.com." : `${label} is not valid.`;
    if (v.rangeUnderflow) return input.dataset.msg || `${label} must be at least ${input.min}.`;
    if (v.rangeOverflow) return input.dataset.msg || `${label} must be at most ${input.max}.`;
    if (v.stepMismatch) return `${label} has too many decimals.`;
    if (v.badInput) return `${label} must be a number.`;
    if (v.customError) return input.validationMessage;
    return "";
  }
  function validate(form) {
    let firstBad = null;
    Array.from(form.elements).filter((el) => el.matches("input, select, textarea")).forEach((input) => {
      if (input.type === "hidden" || input.disabled || input.closest("[hidden]")) { fieldError(input, ""); return; }
      input.setCustomValidity("");
      if (input.dataset.match) {
        const other = $(input.dataset.match, form);
        if (other && other.value !== input.value) input.setCustomValidity("The two passwords don't match.");
      }
      if (input.dataset.notFuture && input.value && new Date(input.value) > new Date()) input.setCustomValidity("This date can't be in the future.");
      if (input.dataset.notPast && input.value && new Date(input.value + "T23:59:59") < new Date()) input.setCustomValidity(input.dataset.notPast);
      if (input.dataset.maxOf) {
        const max = parseFloat(input.dataset.maxOf);
        if (parseFloat(input.value) > max) input.setCustomValidity(input.dataset.msg || `At most ${max}.`);
      }
      const msg = input.checkValidity() ? "" : messageFor(input);
      fieldError(input, msg);
      if (msg && !firstBad) firstBad = input;
    });
    if (firstBad) firstBad.focus();
    return !firstBad;
  }
  $$("form").forEach((form) => {
    form.setAttribute("novalidate", "");
    form.addEventListener("submit", (e) => {
      if (form.matches("[data-confirm]")) return; // handled above
      if (!validate(form)) e.preventDefault();
      else $$("button[type=submit]", form).forEach((b) => { b.setAttribute("aria-busy", "true"); });
    });
    form.addEventListener("input", (e) => { if (e.target.classList.contains("invalid")) { e.target.setCustomValidity(""); fieldError(e.target, e.target.checkValidity() ? "" : messageFor(e.target)); } });
  });
  // digits-only inputs (phone, card)
  $$("input[data-digits]").forEach((i) => i.addEventListener("input", () => {
    const max = parseInt(i.dataset.digits, 10);
    const clean = i.value.replace(/\D/g, "").slice(0, max);
    if (i.dataset.group) i.value = clean.replace(/(\d{4})(?=\d)/g, "$1 "); else i.value = clean;
  }));
  // before submit, strip spaces from grouped card numbers
  $$("form").forEach((form) => form.addEventListener("submit", () => {
    $$("input[data-group]", form).forEach((i) => { i.value = i.value.replace(/\s/g, ""); });
  }, true));

  /* ---------- 4. Show/hide parts of a form ---------- */
  function syncShows(scope = document) {
    $$("[data-show-when]", scope).forEach((el) => {
      const [name, values] = el.dataset.showWhen.split("=");
      const form = el.closest("form") || document;
      const checked = $(`[name="${name}"]:checked`, form);
      const input = checked || $(`select[name="${name}"], input[name="${name}"]:not([type=radio])`, form);
      const show = input && values.split("|").includes(input.value);
      el.hidden = !show;
      $$("input, select, textarea", el).forEach((i) => { i.disabled = !show; });
    });
  }
  document.addEventListener("change", (e) => { if (e.target.name) syncShows(); });
  syncShows();

  /* ---------- 5. Password visibility ---------- */
  $$(".pw button").forEach((b) => b.addEventListener("click", () => {
    const i = b.parentElement.querySelector("input");
    const show = i.type === "password";
    i.type = show ? "text" : "password";
    b.setAttribute("aria-label", show ? "Hide password" : "Show password");
    b.setAttribute("aria-pressed", String(show));
  }));

  /* ---------- 6. Live receipt at checkout ---------- */
  const co = $("#checkout");
  if (co) {
    const fmt = (n) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const base = parseFloat(co.dataset.base);
    const wallet = parseFloat(co.dataset.wallet);
    const update = () => {
      const opt = $("#voucher_id").selectedOptions[0];
      const disc = opt && opt.dataset.discount ? parseFloat(opt.dataset.discount) : 0;
      const total = Math.max(0, base - disc);
      $("#r-discount").textContent = "− " + fmt(disc);
      $("#r-discount-line").hidden = disc <= 0;
      $("#r-voucher").textContent = opt && opt.value ? opt.dataset.code : "";
      $$(".r-total").forEach((el) => { el.textContent = fmt(total); });
      const method = ($("input[name=payment_method]:checked") || {}).value;
      const warn = $("#wallet-warn");
      if (warn) warn.hidden = !(method === "Wallet" && wallet < total);
    };
    document.addEventListener("change", update);
    update();
  }

  /* ---------- 7. Live "minutes away" on order arrivals ---------- */
  function tick() {
    $$("[data-eta]").forEach((el) => {
      const mins = Math.round((new Date(el.dataset.eta) - new Date()) / 60000);
      el.textContent = mins > 0 ? `in about ${mins} min` : (mins === 0 ? "any minute now" : `${-mins} min later than expected`);
    });
  }
  tick(); setInterval(tick, 30000);
})();
