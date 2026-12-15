/* Motion layer for parent pages (motion.css) and the child's report (motion-child.css). Decoration only: it never changes data or blocks a click. */
(() => {
  "use strict";
  if (!window.matchMedia("(prefers-reduced-motion: no-preference)").matches) return;
  const all = selector => [...document.querySelectorAll(selector)];

  // Count a number up inside its own text node, so the words and markup around it stay.
  const countUp = holder => {
    const walker = document.createTreeWalker(holder, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode()) && !/\d/.test(node.data));
    if (!node) return;
    const final = node.data, match = final.match(/\d+/), target = Number(match[0]);
    if (target < 2) return;
    const start = performance.now();
    let written = final;
    const step = now => {
      if (node.data !== written) return; // The page changed the number meanwhile.
      const part = Math.min(1, Math.max(0, (now - start) / 900));
      node.data = written = part === 1 ? final : final.replace(match[0], Math.round(target * (1 - (1 - part) ** 3)));
      if (part < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
    // Background tabs pause frames; the true value must not depend on them.
    setTimeout(() => { if (node.data === written) node.data = final; written = null; }, 1200);
  };
  const NUMBERS = ".overview-stats dd, .figures dd:not(.more), .activity-counts dd, .figures strong";
  const numbersIn = block => [...(block.matches(NUMBERS) ? [block] : []), ...block.querySelectorAll(NUMBERS)].forEach(countUp);

  const reveal = () => {
    const child = document.documentElement.dataset.audience === "child";
    const blocks = all(child ? "main > *, .pair > *" : "main.content > *, .dashboard-bento > *, .overview-stats > *, #children-list > *")
      .filter(block => !block.matches(".dashboard-bento, #children-list, .overview-stats, .pair"));
    blocks.forEach((block, index) => block.style.setProperty("--m-i", Math.min(index, 9)));
    all(".trend-columns, .kid-times, .kid-apps, .list").forEach(list => [...list.children].forEach((row, index) => row.style.setProperty("--m-i", Math.min(index, 9))));
    all(".form-inner > *, .form-inner form > *").forEach((row, index) => row.style.setProperty("--m-i", Math.min(index, 10)));
    const below = blocks.filter(block => block.getBoundingClientRect().top > window.innerHeight);
    blocks.filter(block => !below.includes(block)).forEach(numbersIn);
    if (!below.length) return;
    const seen = new IntersectionObserver(entries => entries.filter(entry => entry.isIntersecting).forEach(({ target }) => {
      seen.unobserve(target);
      target.classList.remove("m-wait");
      numbersIn(target);
    }), { rootMargin: "0px 0px -6% 0px" });
    below.forEach(block => { block.style.setProperty("--m-i", 0); block.classList.add("m-wait"); seen.observe(block); });
    // Printing, find-in-page and keyboard focus must reach every block.
    const showAll = () => below.forEach(block => block.classList.remove("m-wait"));
    window.addEventListener("beforeprint", showAll);
    document.addEventListener("focusin", event => event.target.closest(".m-wait")?.classList.remove("m-wait"));
  };

  document.addEventListener("pointermove", event => {
    if (event.pointerType === "touch") return;
    const card = event.target.closest?.(".card, .hello, .art-panel");
    if (!card) return;
    const box = card.getBoundingClientRect(), x = event.clientX - box.left, y = event.clientY - box.top;
    card.style.setProperty("--mx", `${x}px`);
    card.style.setProperty("--my", `${y}px`);
    if (card.matches(".protection-hero, .hello, .art-panel")) {
      card.style.setProperty("--px", (x / box.width - 0.5).toFixed(2));
      card.style.setProperty("--py", (y / box.height - 0.5).toFixed(2));
    }
  }, { passive: true });

  document.addEventListener("pointerdown", event => {
    const button = event.target.closest?.(".btn");
    if (!button || button.disabled) return;
    const box = button.getBoundingClientRect(), size = box.width * 2, drop = document.createElement("span");
    drop.className = "m-ripple";
    drop.setAttribute("aria-hidden", "true");
    drop.style.cssText = `width:${size}px;height:${size}px;left:${event.clientX - box.left - size / 2}px;top:${event.clientY - box.top - size / 2}px`;
    button.append(drop);
    drop.animate([{ transform: "scale(0)", opacity: 0.3 }, { transform: "scale(1)", opacity: 0 }], { duration: 600, easing: "ease-out" }).onfinish = () => drop.remove();
  });

  // The child's picture hops and throws a few stars when tapped.
  const greet = picture => picture.addEventListener("click", () => {
    const box = picture.getBoundingClientRect();
    picture.classList.remove("hop");
    void picture.offsetWidth;
    picture.classList.add("hop");
    setTimeout(() => picture.classList.remove("hop"), 600);
    for (let index = 0; index < 12; index += 1) {
      const star = document.createElement("span"), angle = Math.PI * 2 * index / 12;
      star.className = "m-star";
      star.textContent = "★";
      star.setAttribute("aria-hidden", "true");
      star.style.left = `${box.left + box.width / 2}px`;
      star.style.top = `${box.top + box.height / 2}px`;
      document.body.append(star);
      star.animate([{ transform: "scale(.4)", opacity: 1 }, { transform: `translate(${Math.cos(angle) * 130}px, ${Math.sin(angle) * 100 - 20}px) rotate(160deg)`, opacity: 0 }], { duration: 900, easing: "cubic-bezier(.1,.7,.3,1)" }).onfinish = () => star.remove();
    }
  });

  // Panels that scripts show by removing [hidden], and counters that change after a decision.
  const watch = () => {
    new MutationObserver(changes => changes.forEach(({ target }) => {
      if (target.hidden || !target.matches("form, section, .pause-box, .rename-form, .card, .auth .field, .auth .note")) return;
      target.classList.remove("m-open");
      void target.offsetWidth;
      target.classList.add("m-open");
    })).observe(document.querySelector("main"), { subtree: true, attributes: true, attributeFilter: ["hidden"] });
    const bump = new MutationObserver(changes => changes.forEach(({ target }) => {
      target.classList.remove("m-bump");
      void target.offsetWidth;
      target.classList.add("m-bump");
    }));
    // Wait for the first count-up, which also writes text.
    setTimeout(() => all("[data-pending-total], [data-pending-count], [data-asking] > span").forEach(node => bump.observe(node, { childList: true })), 1300);
  };

  document.addEventListener("DOMContentLoaded", () => {
    reveal();
    watch();
    all(".hello img").forEach(greet);
    all(".tag.ok, .chip.ok").forEach(chip => chip.classList.add("m-live"));
    const waiting = document.querySelector("[data-pending-total]");
    if (waiting && Number(waiting.textContent) > 0) all('.og-header-actions a[href$="#quick-review"], #quick-review-title').forEach(bell => bell.classList.add("m-ring"));
  });
})();
