/* Family overview: profiles, devices, pairing, quick review, game lock, exit code. */
(() => {
  "use strict";
  const csrf = window.OGK_CSRF, { api, say, busy, confirm, setIcon } = window.OGK;
  const each = (selector, run) => document.querySelectorAll(selector).forEach(run);
  const lineIn = holder => holder.querySelector(".status-line");

  each(".time-pause-form", form => form.addEventListener("submit", async event => {
    event.preventDefault();
    const button = form.querySelector("button[type=submit]");
    const data = new FormData(form);
    const minutes = button.value === "0" ? 0 : Number(data.get("minutes"));
    const status = lineIn(form);
    busy(button, true);
    try {
      await api(form.dataset.url, {csrf, body: {
        minutes, password: data.get("password") || "", totp_code: data.get("totp_code") || null,
      }, errors: {
        invalid_or_locked_password: "Mật khẩu sai hoặc tài khoản đang bị khóa tạm thời.",
        invalid_or_expired_totp: "Mã xác thực sai, hết hạn hoặc đã dùng.",
        totp_temporarily_locked: "Xác thực hai bước đang bị khóa tạm thời.",
        pause_already_active: "Đang có một lượt tạm dừng. Tải lại trang để xem thời hạn.",
        no_valid_policy: "Hồ sơ chưa có quy tắc hợp lệ.",
      }});
      form.reset();
      location.reload();
    } catch (error) {
      say(status, error.message, "error");
      busy(button, false);
    }
  }));

  // ---------- Add a profile ----------
  const createPanel = document.getElementById("child-create"), createForm = document.getElementById("child-create-form");
  const createToggle = document.getElementById("add-child-toggle"), createName = document.getElementById("child-display-name");
  if (createToggle) createToggle.addEventListener("click", () => {
    createPanel.hidden = !createPanel.hidden;
    createToggle.setAttribute("aria-expanded", String(!createPanel.hidden));
    if (!createPanel.hidden) createName.focus();
  });
  createForm.addEventListener("submit", async event => {
    event.preventDefault();
    const button = createForm.querySelector("button[type=submit]"), line = document.getElementById("child-create-status");
    busy(button, true); say(line, "Đang tạo hồ sơ…");
    try {
      await api("/parent/children", { csrf, body: { display_name: createName.value } });
      say(line, "Đã tạo hồ sơ. Đang tải lại…", "ok");
      window.location.reload();
    } catch (error) { say(line, `Không tạo được hồ sơ: ${error.message}`, "error"); busy(button, false); }
  });

  // ---------- Delete a profile ----------
  each(".delete-button", button => button.addEventListener("click", async () => {
    const line = lineIn(button.parentElement);
    const sure = await confirm({
      title: `Xoá toàn bộ dữ liệu của ${button.dataset.childName}?`,
      message: "Hạn mức, lịch, báo cáo và thiết bị của hồ sơ này bị xoá khỏi máy chủ, và các máy đã ghép được yêu cầu xoá phần lưu trên máy. Không thể hoàn tác.",
      confirm: "Xoá vĩnh viễn", danger: true, typed: "XOA",
    });
    if (!sure) { say(line, "Chưa xác nhận nên không có dữ liệu nào bị xoá."); return; }
    busy(button, true); say(line, "Đang gửi yêu cầu xoá…");
    try {
      await api(button.dataset.deleteUrl, { csrf, body: { confirmation: "XOA" } });
      window.location.reload();
    } catch (error) { say(line, `Không xoá được: ${error.message}`, "error"); busy(button, false); }
  }));

  // ---------- Devices ----------
  const deviceErrors = { device_name_required: "Hãy nhập tên.", device_name_too_long: "Tên tối đa 40 ký tự.", device_name_invalid: "Tên có ký tự không hợp lệ.", device_not_found: "Không tìm thấy thiết bị." };
  each(".remove-device", button => button.addEventListener("click", async () => {
    const line = lineIn(button.closest(".device-copy"));
    const sure = await confirm({
      title: `Gỡ ${button.dataset.name}?`,
      message: "Khi máy kết nối lại, giới hạn giờ, chặn ứng dụng và lọc web sẽ ngừng trên máy đó. Báo cáo cũ vẫn được giữ. Muốn dùng lại phải ghép bằng mã mới.",
      confirm: "Gỡ máy", danger: true,
    });
    if (!sure) return;
    busy(button, true); say(line, "Đang gỡ…");
    try {
      await api(button.dataset.removeUrl, { csrf, body: {}, errors: deviceErrors });
      window.location.reload();
    } catch (error) { say(line, `Không gỡ được: ${error.message}`, "error"); busy(button, false); }
  }));
  each(".rename-button", button => {
    const copy = button.closest(".device-copy"), form = copy.querySelector(".rename-form"), input = form.querySelector("input"), line = lineIn(copy);
    const close = () => { form.hidden = true; copy.querySelector(".row-menu summary").focus(); };
    button.addEventListener("click", () => { form.hidden = false; input.value = button.dataset.name; input.focus(); say(line, ""); });
    form.querySelector(".rename-cancel").addEventListener("click", close);
    form.addEventListener("submit", async event => {
      event.preventDefault();
      const save = form.querySelector("button[type=submit]");
      busy(save, true);
      try {
        const body = await api(`/parent/devices/${encodeURIComponent(button.dataset.deviceId)}/name`, { method: "PUT", csrf, body: { name: input.value }, errors: deviceErrors });
        copy.querySelector(".device-name").textContent = body.name;
        button.dataset.name = body.name;
        close();
        say(line, "Đã đổi tên.", "ok");
      } catch (error) { say(line, `Không đổi được tên: ${error.message}`, "error"); }
      finally { busy(save, false); }
    });
  });

  // ---------- Quick review: counters follow each saved decision ----------
  const lower = node => {
    if (!node) return;
    const left = Math.max(0, Number(node.textContent) - 1);
    node.textContent = String(left);
    if (left === 0 && node.matches(".nav-count, .badge, .og-tab-count")) node.remove();
  };
  each(".review-buttons button", button => button.addEventListener("click", async () => {
    const item = button.closest(".review-item"), line = lineIn(item), buttons = item.querySelectorAll("button");
    const approved = button.dataset.decision === "approved";
    if (!approved && !await confirm({ title: "Từ chối yêu cầu này?", message: "Bạn không đổi lại quyết định được.", confirm: "Từ chối", danger: true })) return;
    buttons.forEach(entry => { entry.disabled = true; });
    busy(button, true); say(line, "Đang lưu quyết định…");
    try {
      await api(item.dataset.url + button.dataset.decision, { csrf, body: window.OGK.note(item) });
      item.classList.add("done");
      say(line, approved ? "Đã duyệt. Máy của trẻ nhận khi đang kết nối." : "Đã từ chối.", "ok");
      const card = document.getElementById(`child-${item.dataset.childId}`);
      lower(document.querySelector("[data-pending-total]"));
      lower(document.querySelector("[data-pending-count]"));
      lower(card.querySelector(`.icon-actions a[href$="/requests"] .badge`));
      const asking = card.querySelector(`[data-asking="${item.dataset.url.includes("/reward-tasks/") ? "reward" : "extra_time"}"]`);
      if (asking) {
        lower(asking.querySelector("span"));
        if (asking.querySelector("span").textContent === "0") asking.remove();
      }
      lower(document.querySelector(`.og-nav a[href="#child-${CSS.escape(item.dataset.childId)}"] .nav-count`));
    } catch (error) {
      say(line, `Không lưu được: ${error.message}`, "error");
      buttons.forEach(entry => { entry.disabled = false; });
    } finally { button.removeAttribute("aria-busy"); }
  }));

  // ---------- Device menu and pause panel ----------
  const closeMenus = event => each(".row-menu[open]", menu => {
    if (event.type === "keydown") {
      if (event.key === "Escape") { menu.open = false; menu.querySelector("summary").focus(); }
    } else if (!menu.contains(event.target) || event.target.closest("button")) menu.open = false;
  });
  ["click", "keydown"].forEach(name => document.addEventListener(name, closeMenus));
  each(".pause-toggle", button => button.addEventListener("click", () => {
    const box = document.getElementById(button.getAttribute("aria-controls"));
    box.hidden = !box.hidden;
    button.setAttribute("aria-expanded", String(!box.hidden));
    if (!box.hidden) box.querySelector("select, button").focus();
  }));

  // ---------- Game lock ----------
  const lockErrors = { no_paired_device: "Chưa có thiết bị nào được ghép cho hồ sơ này.", manual_lock_unavailable: "Máy chủ chưa sẵn sàng, thử lại sau." };
  each(".lock-button", button => button.addEventListener("click", async () => {
    const panel = button.closest(".lock-panel"), line = lineIn(panel), action = button.dataset.locked === "true" ? "unlock" : "lock";
    busy(button, true); say(line, action === "lock" ? "Đang gửi lệnh khoá…" : "Đang gửi lệnh mở khoá…");
    try {
      const body = await api(button.dataset.lockUrl + action, { csrf, errors: lockErrors });
      const locked = Boolean(body.locked);
      panel.classList.toggle("is-locked", locked);
      button.dataset.locked = String(locked);
      button.textContent = locked ? "Mở khoá trò chơi" : "Khoá trò chơi";
      panel.querySelector(".lock-state").hidden = false;
      button.classList.toggle("btn-primary", locked);
      button.classList.toggle("btn-danger-quiet", !locked);
      setIcon(panel, locked ? "lock" : "unlock");
      panel.querySelector(".lock-title").textContent = locked ? "Trò chơi đang bị khoá" : "Trò chơi mở theo hạn mức và lịch";
      if (body.status_text) panel.querySelector(".lock-detail").textContent = `Lệnh gần nhất: ${body.status_text}.`;
      say(line, body.message || "", "ok");
    } catch (error) { say(line, `Không gửi được lệnh: ${error.message}`, "error"); }
    finally { busy(button, false); }
  }));

  // ---------- Exit code ----------
  const exitErrors = { exit_code_invalid: "Mã gồm 4 đến 8 chữ số.", exit_code_unavailable: "Máy chủ chưa sẵn sàng, thử lại sau." };
  each(".exit-panel", panel => {
    const form = panel.querySelector(".rename-form"), input = form.querySelector("input"), line = lineIn(panel);
    const edit = panel.querySelector(".exit-edit"), remove = panel.querySelector(".exit-remove");
    const close = () => { form.hidden = true; input.value = ""; edit.focus(); };
    const send = async (method, body) => {
      const buttons = form.querySelectorAll("button");
      buttons.forEach(item => { item.disabled = true; });
      say(line, "Đang lưu…");
      try {
        const result = await api(panel.dataset.exitUrl, { method, csrf, body, errors: exitErrors });
        panel.dataset.set = String(result.set);
        remove.hidden = !result.set;
        edit.textContent = result.set ? "Đổi mã" : "Đặt mã";
        panel.querySelector(".exit-title").textContent = result.set ? "Đã đặt mã thoát" : "Chưa đặt mã thoát";
        close();
        say(line, `${result.set ? "Đã lưu mã." : "Đã xoá mã."} Máy của trẻ nhận thay đổi trong khoảng một phút khi đang kết nối.`, "ok");
      } catch (error) { say(line, `Không lưu được: ${error.message}`, "error"); }
      finally { buttons.forEach(item => { item.disabled = false; }); }
    };
    edit.addEventListener("click", () => { form.hidden = false; say(line, ""); input.focus(); });
    form.querySelector(".rename-cancel").addEventListener("click", close);
    form.addEventListener("submit", event => { event.preventDefault(); send("PUT", { code: input.value }); });
    remove.addEventListener("click", async () => {
      if (await confirm({ title: "Xoá mã thoát?", message: "Sau đó trẻ tự tắt OpenGuard được và các giới hạn ngừng.", confirm: "Xoá mã", danger: true })) send("DELETE");
    });
  });

  // ---------- Hand this screen to the child (read-only view) ----------
  each(".child-view-button", button => button.addEventListener("click", async () => {
    const form = button.closest("form"), line = lineIn(form);
    const sure = await confirm({ title: "Chuyển máy này cho trẻ xem?", message: "Trang chuyển sang báo cáo dành cho trẻ. Muốn quay lại phần phụ huynh, bạn cần đăng nhập lại.", confirm: "Chuyển cho trẻ" });
    if (!sure) return;
    busy(button, true); say(line, "Đang chuyển sang chế độ trẻ…");
    try {
      const response = await fetch(form.action, { method: "POST", credentials: "same-origin", cache: "no-store", headers: { "X-CSRF-Token": csrf } });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      window.location.assign(response.url);
    } catch (error) { say(line, `Không mở được chế độ trẻ: ${error.message}`, "error"); busy(button, false); }
  }));
})();
