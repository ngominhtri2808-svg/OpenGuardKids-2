/* Ready sentences, the optional note on a decision, and answers to the child's opinions.
   Loaded after ui.js; pages set window.OGK_CSRF first. */
(() => {
  "use strict";
  const { api, say, busy } = window.OGK;

  // A ready sentence only fills the box; the parent can still change it.
  document.addEventListener("click", event => {
    const chip = event.target.closest(".say-chip");
    if (!chip) return;
    const box = chip.closest("[data-say]").querySelector("input, textarea");
    box.value = chip.textContent;
    box.focus();
  });

  /** Body for a decision; a blank note means the child sees the neutral default. */
  window.OGK.note = holder => {
    const box = holder.querySelector(".reply-note input");
    return { note: box ? box.value.trim() : "" };
  };

  const lower = node => {
    if (!node) return;
    const left = Math.max(0, Number(node.textContent) - 1);
    node.textContent = String(left);
    if (left === 0) node.remove();
  };
  const errors = { opinion_already_replied: "Ý kiến này đã được trả lời. Tải lại trang để xem.", opinion_not_found: "Không tìm thấy ý kiến này." };
  document.querySelectorAll(".opinion").forEach(card => {
    const line = card.querySelector(".status-line"), form = card.querySelector(".opinion-form");
    if (!form) return;
    const open = card.querySelector(".opinion-open"), seen = card.querySelector(".opinion-seen"), row = open.parentElement;
    const toggle = on => { form.hidden = !on; row.hidden = on; open.setAttribute("aria-expanded", String(on)); (on ? form.querySelector("textarea") : open).focus(); };
    const answered = () => {
      if (card.dataset.state === "new") document.querySelectorAll(`[data-new-opinions="${CSS.escape(card.dataset.childId)}"], [data-new-opinions=""]`).forEach(lower);
    };
    open.addEventListener("click", () => toggle(true));
    form.querySelector(".opinion-cancel").addEventListener("click", () => toggle(false));
    if (seen) seen.addEventListener("click", async () => {
      busy(seen, true);
      try {
        await api(card.dataset.url + "seen", { csrf: window.OGK_CSRF, body: {}, errors });
        answered();
        card.dataset.state = "seen";
        seen.remove();
        say(line, "Đã báo cho con là bạn đã xem.", "ok");
      } catch (error) { say(line, `Không lưu được: ${error.message}`, "error"); busy(seen, false); }
    });
    form.addEventListener("submit", async event => {
      event.preventDefault();
      const button = form.querySelector("[type=submit]"), text = form.querySelector("textarea").value.trim();
      if (!text) return;
      busy(button, true);
      try {
        const result = await api(card.dataset.url + "reply", { csrf: window.OGK_CSRF, body: { text }, errors });
        answered();
        card.dataset.state = "replied";
        const reply = card.querySelector(".opinion-reply");
        reply.querySelector("span").textContent = result.reply;
        reply.hidden = false;
        form.remove(); row.remove();
        say(line, "Đã gửi. Con thấy câu trả lời khi máy đang kết nối.", "ok");
      } catch (error) { say(line, `Không gửi được: ${error.message}`, "error"); busy(button, false); }
    });
  });
})();
