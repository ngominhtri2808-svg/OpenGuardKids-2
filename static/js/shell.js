/* Parent page shell: menu drawer, icon-only menu, child switcher, sign out.
   Stores only the menu width choice ("slim") in localStorage. */
(() => {
  "use strict";
  const NAV_KEY = "ogk-nav", root = document.documentElement;
  try { if (localStorage.getItem(NAV_KEY) === "slim") root.dataset.nav = "slim"; } catch (_) { /* private mode */ }

  const setUpCollapse = button => {
    const paint = () => {
      const slim = root.dataset.nav === "slim";
      button.setAttribute("aria-pressed", String(slim));
      button.querySelector("span").textContent = slim ? "Mở rộng menu" : "Thu gọn menu";
      // With only icons showing, each entry keeps its name as a tooltip.
      document.querySelectorAll(".og-sidebar .og-nav a, .og-sidebar .og-tool").forEach(item => {
        const text = item.querySelector(".nav-text, span");
        if (slim && text) item.title = text.textContent; else if (!item.dataset.notifyToggle) item.removeAttribute("title");
      });
    };
    button.addEventListener("click", () => {
      const slim = root.dataset.nav !== "slim";
      if (slim) root.dataset.nav = "slim"; else delete root.dataset.nav;
      try { if (slim) localStorage.setItem(NAV_KEY, "slim"); else localStorage.removeItem(NAV_KEY); } catch (_) { /* private mode */ }
      paint();
    });
    paint();
  };

  const setUpDrawer = button => {
    const drawer = document.getElementById("og-sidebar"), page = document.querySelector(".og-page");
    let backdrop = null;
    const set = open => {
      if (open === Boolean(backdrop)) return;
      drawer.classList.toggle("tools-open", open);
      button.setAttribute("aria-expanded", String(open));
      page.inert = open;
      if (open) {
        backdrop = document.createElement("div");
        backdrop.className = "og-backdrop";
        backdrop.addEventListener("click", () => set(false));
        document.body.append(backdrop);
        (drawer.querySelector("a.active") || drawer.querySelector("a")).focus();
      } else {
        backdrop.remove();
        backdrop = null;
        button.focus();
      }
    };
    button.addEventListener("click", () => set(true));
    document.addEventListener("keydown", event => { if (event.key === "Escape") set(false); });
    drawer.addEventListener("click", event => { if (event.target.closest("a")) set(false); });
    window.matchMedia("(min-width: 1025px)").addEventListener("change", () => set(false));
  };

  // Child pages: list the parent's own children so the same page opens for another child.
  const setUpSwitch = async box => {
    const current = box.dataset.childSwitch, select = box.querySelector("select");
    let children;
    try {
      const response = await fetch("/parent/child-names", { credentials: "same-origin", cache: "no-store" });
      if (!response.ok) return;
      children = (await response.json()).children;
    } catch (_) { return; }
    const mine = children.find(child => child.id === current);
    if (mine && mine.pending) {
      [[document.querySelector('.og-tabbar a[href$="/requests"]'), "og-tab-count"], [document.querySelector('.og-nav a[href$="/requests"]'), "nav-count"]].forEach(([link, name]) => {
        if (!link) return;
        const count = document.createElement("b");
        count.className = name;
        count.textContent = mine.pending;
        link.append(count);
      });
    }
    const page = document.querySelector(".og-nav .og-child a.active");
    if (!mine || children.length < 2 || !page) return;
    children.forEach(child => select.add(new Option(child.pending ? `${child.name} (${child.pending} chờ)` : child.name, child.id)));
    select.value = current;
    select.addEventListener("change", () => {
      const target = page.getAttribute("href").replace(`/children/${current}/`, `/children/${encodeURIComponent(select.value)}/`);
      select.value = current; // The parent may stay to save changes.
      window.location.assign(target);
    });
    box.hidden = false;
    document.body.classList.add("has-switch");
  };

  const setUpLogout = button => button.addEventListener("click", async () => {
    const status = document.getElementById("dashboard-logout-status"), label = button.querySelector("span");
    button.disabled = true; label.textContent = "Đang đăng xuất…"; status.textContent = "";
    try {
      const session = await fetch("/auth/session", { credentials: "same-origin", cache: "no-store" });
      const csrf = session.ok ? (await session.json()).csrf_token : "";
      const response = await fetch("/auth/logout", { method: "POST", credentials: "same-origin", cache: "no-store", headers: csrf ? { "X-CSRF-Token": csrf } : {} });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      location.replace("/auth/login");
    } catch (error) {
      status.textContent = `Không đăng xuất được: ${error.message}. Hãy tải lại trang rồi thử lại.`;
      button.disabled = false; label.textContent = "Đăng xuất";
    }
  });

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-nav-collapse]").forEach(setUpCollapse);
    document.querySelectorAll("[data-tools-toggle]").forEach(setUpDrawer);
    document.querySelectorAll("[data-child-switch]").forEach(setUpSwitch);
    document.querySelectorAll("#dashboard-logout").forEach(setUpLogout);
    // Phone tab chooser: a tap elsewhere or Escape closes it.
    const closePicks = event => document.querySelectorAll(".og-tab-pick[open]").forEach(pick => {
      if (event.type === "keydown" ? event.key === "Escape" : !pick.contains(event.target)) pick.open = false;
    });
    ["click", "keydown"].forEach(name => document.addEventListener(name, closePicks));
  });
})();
