/* One-time pairing code, shared by the family overview and the install guide. */
(() => {
  "use strict";
  const csrf = window.OGK_CSRF, { api, say, busy, confirm } = window.OGK;
  const each = (selector, run) => document.querySelectorAll(selector).forEach(run);

  // ---------- Pairing: consent first, then a one-time code ----------
  each(".pair-button", button => button.addEventListener("click", async () => {
    const box = button.parentElement, line = box.querySelector(".pair-status"), result = box.querySelector(".pair-result");
    busy(button, true); result.hidden = true; say(line, "Đang tải nội dung đồng ý…");
    try {
      const consent = await api("/enroll/consent", { method: "GET" });
      say(line, "");
      const agreed = await confirm({
        title: "Đồng ý ghép thiết bị",
        message: `${consent.statement}\n\nChỉ tiếp tục nếu bạn là người giám hộ và đồng ý ghép thiết bị này.`,
        confirm: "Tôi đồng ý, tạo mã",
      });
      if (!agreed) { say(line, "Bạn đã huỷ. Chưa tạo mã ghép."); return; }
      say(line, "Đang tạo mã dùng một lần…");
      const code = await api("/enroll/codes", { csrf, body: { child_id: button.dataset.childId, consent_confirmed: true, consent_statement_version: consent.version } });
      const until = new Date(code.expires_at).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit", hour12: false });
      result.querySelector(".pair-code").textContent = code.code;
      result.querySelector(".pair-expiry").textContent = `Dùng một lần, hết hạn lúc ${until}. Đừng gửi mã qua tin nhắn.`;
      result.hidden = false;
      say(line, "Đã tạo mã ghép.", "ok");
    } catch (error) { say(line, `Không tạo được mã: ${error.message}`, "error"); }
    finally { busy(button, false); }
  }));
})();
