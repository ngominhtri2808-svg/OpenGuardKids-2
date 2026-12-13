/*
 * OpenGuard Kids — opt-in browser notice when a child request waits.
 *
 * Off until the parent presses "Báo khi có yêu cầu mới" and the browser
 * grants permission. While a parent page stays open, it asks
 * /parent/pending-summary once a minute. That answer holds counts only, so
 * the notice never shows a child's name, a website or an app. It stores only
 * "on" and the last count it saw in localStorage.
 */
(() => {
  const ON_KEY = "ogk-notify";
  const LAST_KEY = "ogk-notify-last";
  const POLL_MS = 60000;
  const supported = "Notification" in window && window.isSecureContext;
  let timer = null;
  let unanswered = false;

  const read = key => { try { return localStorage.getItem(key); } catch (_) { return null; } };
  const write = (key, value) => { try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch (_) { /* private mode */ } };
  const enabled = () => supported && read(ON_KEY) === "on" && Notification.permission === "granted";

  // One line under the button, so a press always has a visible answer.
  const say = (button, text, state) => {
    let line = button.nextElementSibling;
    if (!line || !line.classList.contains("og-notify-status")) {
      line = document.createElement("p");
      line.className = "og-notify-status";
      line.setAttribute("role", "status");
      button.after(line);
    }
    line.dataset.state = state;
    line.textContent = text;
    line.hidden = !text;
  };
  const explain = button => {
    if (enabled()) say(button, "Đang bật. Giữ trang này mở để nhận thông báo.", "on");
    else if (Notification.permission === "denied") say(button, "Chưa bật: trình duyệt đang chặn. Bấm biểu tượng bên trái địa chỉ trang, cho phép Thông báo rồi tải lại.", "off");
    else if (unanswered) say(button, "Chưa bật: bạn chưa chọn Cho phép. Hãy bấm lại.", "off");
    else say(button, "", "idle");
  };

  const paint = () => {
    document.querySelectorAll("[data-notify-toggle]").forEach(button => {
      if (!supported) { button.hidden = true; return; }
      button.hidden = false;
      const on = enabled();
      const blocked = Notification.permission === "denied";
      button.setAttribute("aria-pressed", String(on));
      const label = button.querySelector("[data-notify-label]");
      if (label) label.textContent = on ? "Đang báo yêu cầu mới" : blocked ? "Trình duyệt đã chặn thông báo" : unanswered ? "Chưa được phép báo — bấm lại" : "Báo khi có yêu cầu mới";
      OGK.setIcon(button, on ? "bell" : "bell-off");
      button.title = blocked || unanswered
        ? "Hãy cho phép thông báo của trang này trong cài đặt trình duyệt rồi bấm lại."
        : "Chỉ báo khi trang phụ huynh đang mở. Thông báo chỉ có số yêu cầu, không có tên con hay trang web.";
      explain(button);
    });
  };

  const check = async () => {
    if (!enabled()) return;
    try {
      const response = await fetch("/parent/pending-summary", { credentials: "same-origin", cache: "no-store" });
      if (response.status === 401) { stop(); return; }
      if (!response.ok) return;
      const total = Number((await response.json()).total) || 0;
      const previous = read(LAST_KEY);
      write(LAST_KEY, String(total));
      const last = Number(previous);
      // The first answer after switching on only sets the baseline.
      if (previous !== null && Number.isFinite(last) && total > last) {
        const added = total - last;
        const notice = new Notification("OpenGuard Kids", {
          body: `Có ${added} yêu cầu mới của con đang chờ bạn duyệt.`,
          tag: "ogk-pending",
        });
        notice.onclick = () => { window.focus(); location.href = "/parent/dashboard"; notice.close(); };
      }
    } catch (_) { /* offline: try again next minute */ }
  };

  const start = () => {
    if (timer !== null || !enabled()) return;
    check();
    timer = setInterval(check, POLL_MS);
  };
  const stop = () => { if (timer !== null) { clearInterval(timer); timer = null; } };

  document.addEventListener("DOMContentLoaded", () => {
    paint();
    document.querySelectorAll("[data-notify-toggle]").forEach(button => button.addEventListener("click", async () => {
      if (!supported) return;
      if (enabled()) {
        write(ON_KEY, null); write(LAST_KEY, null); stop();
      } else {
        say(button, "Đang chờ bạn cho phép. Nếu không thấy hộp hỏi, bấm biểu tượng bên trái địa chỉ trang và cho phép Thông báo.", "idle");
        const permission = Notification.permission === "granted" ? "granted" : await Notification.requestPermission();
        unanswered = permission === "default";
        if (permission === "granted") { write(ON_KEY, "on"); start(); }
      }
      paint();
    }));
    start();
  });
})();
