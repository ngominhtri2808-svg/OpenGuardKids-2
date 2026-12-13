/* OpenGuard Kids UI kit for every page: theme, dialogs, toasts, status lines,
   unsaved-change notice, connection banner and one request helper (OGK.api).
   Loaded in <head> so the saved theme applies before first paint.
   This file stores only the theme choice ("light"/"dark") in localStorage. */
window.OGK = (() => {
  "use strict";
  const KEY = "ogk-theme";
  const root = document.documentElement;
  const saved = (() => { try { return localStorage.getItem(KEY); } catch (_) { return null; } })();
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;

  const icon = name => {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg"), use = document.createElementNS(ns, "use");
    svg.setAttribute("class", "icon");
    svg.setAttribute("aria-hidden", "true");
    use.setAttribute("href", `/static/icons.svg#${name}`);
    svg.append(use);
    return svg;
  };
  const setIcon = (holder, name) => {
    const use = holder && (holder.matches("use") ? holder : holder.querySelector("use"));
    if (use) use.setAttribute("href", `/static/icons.svg#${name}`);
  };
  const element = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  const applyTheme = theme => {
    root.dataset.theme = theme;
    document.querySelectorAll("[data-theme-toggle]").forEach(button => {
      const dark = theme === "dark";
      button.setAttribute("aria-pressed", String(dark));
      button.querySelector("[data-theme-label]").textContent = dark ? "Giao diện sáng" : "Giao diện tối";
      setIcon(button, dark ? "sun" : "moon");
    });
  };
  applyTheme(saved === "dark" || saved === "light" ? saved : (prefersDark ? "dark" : "light"));

  // ---------- Requests ----------
  const knownErrors = {
    authentication_required: "Phiên đăng nhập đã hết. Hãy đăng nhập lại.",
    not_authenticated: "Phiên đăng nhập đã hết. Hãy đăng nhập lại.",
    csrf_validation_failed: "Trang này đã cũ vì bạn mở OpenGuard ở thẻ khác. Tải lại trang rồi thử lại.",
    login_csrf_validation_failed: "Trang này đã cũ. Tải lại trang rồi thử lại.",
    registration_csrf_validation_failed: "Trang này đã cũ. Tải lại trang rồi thử lại.",
    totp_not_enabled: "Xác thực hai bước đang tắt. Tải lại trang để xem trạng thái mới.",
    child_not_found: "Không tìm thấy hồ sơ này.",
    request_already_decided: "Yêu cầu này đã được quyết định trước đó.",
    request_not_found: "Không tìm thấy yêu cầu.",
    invalid_password: "Mật khẩu không đúng.",
    account_temporarily_locked: "Nhập sai nhiều lần nên tài khoản tạm khoá. Hãy thử lại sau.",
    invalid_or_expired_totp: "Mã xác thực sai, đã dùng hoặc hết hạn.",
    totp_temporarily_locked: "Thử mã quá nhiều lần. Hãy đợi 15 phút.",
  };
  const detailText = detail => Array.isArray(detail)
    ? detail.map(issue => `${Array.isArray(issue.loc) ? issue.loc.slice(1).join(".") : "dữ liệu"}: ${issue.msg || "giá trị không hợp lệ"}`).join("; ")
    : typeof detail === "string" ? detail : "";
  /** Send one same-origin request. Returns the JSON body or throws an Error with a readable message. */
  const api = async (url, { method = "POST", body, csrf, errors = {} } = {}) => {
    const headers = { Accept: "application/json" };
    if (csrf) headers["X-CSRF-Token"] = csrf;
    if (body !== undefined) headers["Content-Type"] = "application/json";
    let response;
    try {
      response = await fetch(url, { method, credentials: "same-origin", cache: "no-store", headers, body: body === undefined ? undefined : JSON.stringify(body) });
    } catch (_) {
      throw new Error("Không kết nối được máy chủ. Kiểm tra mạng rồi thử lại.");
    }
    const result = await response.json().catch(() => ({}));
    if (response.ok) return result;
    const detail = detailText(result.detail);
    throw new Error(errors[detail] || knownErrors[detail] || (response.status === 429 ? "Bạn thao tác quá nhanh. Đợi một phút rồi thử lại." : detail || `HTTP ${response.status}`));
  };

  /** Write a status line; kind is "busy", "ok" or "error". */
  const say = (line, text, kind = "busy") => { line.dataset.kind = kind; line.textContent = text; };
  /** Disable a button and show its spinner while work runs. */
  const busy = (button, on) => { button.disabled = on; if (on) button.setAttribute("aria-busy", "true"); else button.removeAttribute("aria-busy"); };

  // ---------- Dialog ----------
  let dialogCount = 0;
  /** Ask before an important change. Resolves true only when the parent confirms.
      With `typed`, the confirm button works only after that exact text is entered. */
  const confirm = ({ title, message = "", confirm: yes = "Tiếp tục", cancel = "Huỷ", danger = false, typed = "" }) => new Promise(resolve => {
    const id = `ogk-dialog-${++dialogCount}`;
    const dialog = element("dialog", "dialog"), form = element("form"), heading = element("h2", "", title), text = element("p", "", message);
    form.method = "dialog";
    heading.id = `${id}-title`; text.id = `${id}-text`;
    dialog.setAttribute("aria-labelledby", heading.id);
    dialog.setAttribute("aria-describedby", text.id);
    const actions = element("div", "dialog-actions");
    const no = element("button", "btn btn-secondary", cancel), ok = element("button", `btn ${danger ? "btn-danger" : "btn-primary"}`, yes);
    no.type = "button"; ok.type = "submit"; ok.value = "yes";
    actions.append(no, ok);
    form.append(heading, text);
    if (typed) {
      const field = element("div", "field"), label = element("label", "", `Nhập ${typed} để xác nhận`), input = element("input", "input");
      input.id = `${id}-typed`; input.autocomplete = "off"; input.spellcheck = false; label.htmlFor = input.id;
      ok.disabled = true;
      input.addEventListener("input", () => { ok.disabled = input.value !== typed; });
      field.append(label, input);
      form.append(field);
    }
    form.append(actions);
    dialog.append(form);
    no.addEventListener("click", () => dialog.close(""));
    dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(""); });
    dialog.addEventListener("close", () => { resolve(dialog.returnValue === "yes"); dialog.remove(); });
    document.body.append(dialog);
    dialog.showModal();
    // Enter must never confirm something destructive by accident.
    (typed ? dialog.querySelector("input") : danger ? no : ok).focus();
  });

  // ---------- Toasts ----------
  // They mirror status lines; the line keeps its aria-live role, so the toast is aria-hidden.
  let stack;
  const toast = (text, kind) => {
    if (!stack) {
      stack = element("div", "og-toasts");
      stack.setAttribute("aria-hidden", "true");
      document.body.append(stack);
    }
    const item = element("div", `og-toast og-toast-${kind}`);
    item.append(icon(kind === "ok" ? "check" : "alert"), element("span", "", text));
    stack.append(item);
    while (stack.children.length > (window.innerWidth <= 680 ? 1 : 3)) stack.firstChild.remove();
    setTimeout(() => item.classList.add("leaving"), 3600);
    setTimeout(() => item.remove(), 4000);
  };
  // No toast when the status line itself can already be read on screen.
  const readable = line => {
    const box = line.getBoundingClientRect(), bar = document.querySelector(".og-tabbar");
    return box.height >= 12 && box.top >= 60 && box.bottom <= window.innerHeight - (bar ? bar.offsetHeight : 0);
  };
  const watchStatus = () => {
    const seen = new WeakMap();
    new MutationObserver(records => {
      const touched = new Set();
      records.forEach(record => {
        const node = record.target.nodeType === 1 ? record.target : record.target.parentElement;
        const line = node && node.closest(".status-line");
        if (line) touched.add(line);
      });
      setTimeout(() => touched.forEach(line => {
        const text = line.textContent.trim(), kind = line.dataset.kind;
        if (text === seen.get(line)) return;
        seen.set(line, text);
        if (text && (kind === "ok" || kind === "error") && !readable(line)) toast(text.length > 140 ? `${text.slice(0, 137)}…` : text, kind);
      }), 0);
    }).observe(document.body, { subtree: true, childList: true, characterData: true });
  };

  // ---------- Unsaved changes ----------
  // Forms marked data-unsaved="<inputs>" say so until the page reports "ogk-saved".
  const watchUnsaved = form => {
    const note = form.querySelector(".version");
    const read = () => JSON.stringify([...form.querySelectorAll(form.dataset.unsaved)].map(i => i.type === "checkbox" ? i.checked : i.value));
    let last = read(), sent = last, timer = 0;
    const original = note.textContent;
    const show = () => {
      const changed = read() !== last;
      note.classList.toggle("unsaved", changed);
      form.classList.toggle("is-unsaved", changed);
      note.textContent = changed ? "Có thay đổi chưa lưu" : (form.dataset.saved ? "Đang dùng cài đặt đã lưu" : original);
    };
    const later = () => { clearTimeout(timer); timer = setTimeout(show, 0); };
    ["input", "change"].forEach(name => form.addEventListener(name, later));
    form.addEventListener("submit", () => { sent = read(); }, true);
    form.addEventListener("ogk-saved", () => { last = sent; form.dataset.saved = "1"; show(); });
    window.addEventListener("beforeunload", event => { if (read() !== last) event.preventDefault(); });
  };

  // ---------- Connection banner ----------
  const watchConnection = () => {
    const bar = element("div", "og-offline");
    bar.setAttribute("role", "status");
    bar.hidden = true;
    (document.querySelector(".og-page") || document.body).prepend(bar);
    const update = () => {
      bar.hidden = navigator.onLine;
      bar.replaceChildren(...(navigator.onLine ? [] : [icon("offline"), element("span", "", "Máy này đang mất mạng. Thay đổi chưa lưu được cho đến khi có mạng lại.")]));
    };
    ["online", "offline"].forEach(name => window.addEventListener(name, update));
    update();
  };

  // Times are always written the Vietnamese way, whatever the browser language.
  const localTimes = () => document.querySelectorAll("time.local-time").forEach(item => {
    const date = new Date(item.dateTime);
    if (!Number.isNaN(date.valueOf())) item.textContent = date.toLocaleString("vi-VN", { hour: "2-digit", minute: "2-digit", day: "2-digit", month: "2-digit", year: "numeric", hour12: false });
  });

  document.addEventListener("DOMContentLoaded", () => {
    applyTheme(root.dataset.theme);
    document.querySelectorAll("[data-theme-toggle]").forEach(button => button.addEventListener("click", () => {
      const next = root.dataset.theme === "dark" ? "light" : "dark";
      try { localStorage.setItem(KEY, next); } catch (_) { /* private mode: theme lasts this page only */ }
      applyTheme(next);
    }));
    localTimes();
    document.querySelectorAll("form[data-unsaved]").forEach(watchUnsaved);
    watchConnection();
    watchStatus();
  });
  return { api, say, busy, confirm, icon, setIcon, element };
})();
