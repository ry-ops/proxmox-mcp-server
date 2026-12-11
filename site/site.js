// proxmox-mcp-server site. Small, dependency-free, and optional: every page reads fine without it.
(() => {
  const d = document, root = d.documentElement;
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Light / dark toggle. The inline script in <head> applied a saved choice before paint.
  const t = d.querySelector(".toggle");
  if (t) {
    const dark = () => root.dataset.theme ? root.dataset.theme === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    const label = () => { t.setAttribute("aria-pressed", String(dark())); };
    label();
    t.addEventListener("click", () => {
      root.dataset.theme = dark() ? "light" : "dark";
      try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {}
      label();
    });
  }

  // Reveal lists as they scroll in, run counters once, and pause art that is off screen.
  const count = el => {
    const end = +el.dataset.count;
    if (still || !end) { el.textContent = end.toLocaleString("en-US"); return; }
    const t0 = performance.now(), ms = 1100;
    const step = now => {
      const k = Math.min(1, (now - t0) / ms), v = Math.round(end * (1 - Math.pow(1 - k, 3)));
      el.textContent = v.toLocaleString("en-US");
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver(es => es.forEach(e => {
      const el = e.target;
      if (el.classList.contains("art")) { el.classList.toggle("paused", !e.isIntersecting); return; }
      if (!e.isIntersecting) return;
      el.classList.add("in");
      if (el.dataset.count) count(el);
      io.unobserve(el);
    }), { rootMargin: "0px 0px -10% 0px" });
    d.querySelectorAll("[data-reveal],[data-count],.art").forEach(el => io.observe(el));
  } else {
    d.querySelectorAll("[data-reveal]").forEach(el => el.classList.add("in"));
  }

  // Toolset picker on the tool map: dims the areas a PROXMOX_TOOLSETS value would leave out.
  const map = d.querySelector(".map");
  d.querySelectorAll("[data-sets]").forEach(b => b.addEventListener("click", () => {
    d.querySelectorAll("[data-sets]").forEach(o => o.setAttribute("aria-pressed", String(o === b)));
    const sets = b.dataset.sets ? b.dataset.sets.split(",") : null;
    map.querySelectorAll("a[data-set]").forEach(a => a.classList.toggle("off", !!sets && !sets.includes(a.dataset.set)));
    const sum = d.querySelector(".sum b");
    sum.dataset.count = b.dataset.total; count(sum); delete sum.dataset.count;
    d.querySelector(".sum .env").textContent = b.dataset.env;
  }));

  // Copy buttons on code blocks.
  if (navigator.clipboard) d.querySelectorAll("pre").forEach(pre => {
    const b = d.createElement("button");
    b.className = "copy"; b.type = "button"; b.textContent = "Copy";
    b.addEventListener("click", () => navigator.clipboard.writeText((pre.querySelector("code") || pre).textContent).then(() => {
      b.textContent = "Copied"; setTimeout(() => { b.textContent = "Copy"; }, 1600);
    }));
    pre.appendChild(b);
  });

  // Tool reference filter: search box plus kind chips. The URL hash keeps working as a deep link.
  const q = d.getElementById("q");
  if (q) {
    const rows = [...d.querySelectorAll(".tools tbody tr")];
    const kinds = [...d.querySelectorAll("[data-kind]")];
    const out = d.querySelector(".count"), none = d.querySelector(".none");
    const apply = () => {
      const words = q.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
      const kind = (kinds.find(k => k.getAttribute("aria-pressed") === "true") || {}).dataset?.kind || "";
      let n = 0;
      rows.forEach(r => {
        const hit = words.every(w => r.dataset.text.includes(w)) && (!kind || r.dataset.k.split(" ").includes(kind));
        r.hidden = !hit; n += hit;
      });
      d.querySelectorAll(".area").forEach(s => { s.hidden = !s.querySelector("tbody tr:not([hidden])"); });
      out.textContent = n === rows.length ? `${n} tools` : `${n} of ${rows.length} tools`;
      none.style.display = n ? "none" : "block";
    };
    q.addEventListener("input", apply);
    kinds.forEach(k => k.addEventListener("click", () => {
      kinds.forEach(o => o.setAttribute("aria-pressed", String(o === k)));
      apply();
    }));
    const p = new URLSearchParams(location.search).get("q");
    if (p) { q.value = p; apply(); }
  }
  // Live star count: public GitHub API, no token, cached for an hour. The number has a reserved
  // slot, so nothing moves when it arrives; if the API is unreachable the buttons just say Star.
  const starEls = d.querySelectorAll("[data-stars]");
  if (starEls.length) {
    const repo = starEls[0].dataset.stars, key = "stars:" + repo;
    const fmt = n => n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1).replace(/\.0$/, "") + "k" : String(n);
    const show = n => starEls.forEach(el => {
      el.textContent = fmt(n);
      el.setAttribute("aria-label", `${n.toLocaleString("en-US")} stars`);
    });
    let cached = null;
    try { cached = JSON.parse(localStorage.getItem(key) || "null"); } catch (e) {}
    if (cached && typeof cached.n === "number") show(cached.n);
    if (!cached || Date.now() - cached.t > 36e5) {
      fetch("https://api.github.com/repos/" + repo, { headers: { Accept: "application/vnd.github+json" } })
        .then(r => r.ok ? r.json() : Promise.reject(r.status))
        .then(j => {
          if (typeof j.stargazers_count !== "number") return;
          show(j.stargazers_count);
          try { localStorage.setItem(key, JSON.stringify({ n: j.stargazers_count, t: Date.now() })); } catch (e) {}
        })
        .catch(() => { if (!cached) root.classList.add("nostars"); });
    }
  }

  // Share: native share sheet where the browser has one, and copy link everywhere.
  if (navigator.share) root.classList.add("can-share");
  d.querySelectorAll(".share .native").forEach(b => b.addEventListener("click", () => {
    navigator.share({ title: d.title, url: b.dataset.url }).catch(() => {});
  }));
  d.querySelectorAll(".share .copylink").forEach(b => b.addEventListener("click", () => {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(b.dataset.url).then(() => {
      b.textContent = "Link copied"; setTimeout(() => { b.textContent = "Copy link"; }, 1600);
    });
  }));

  // Pause all motion. Saved, so it stays paused on the next visit.
  const mo = d.querySelector(".motion");
  if (mo) {
    const sync = () => {
      const off = root.classList.contains("still");
      mo.setAttribute("aria-pressed", String(off));
      mo.textContent = off ? "Play motion" : "Pause motion";
    };
    sync();
    mo.addEventListener("click", () => {
      root.classList.toggle("still");
      try { localStorage.setItem("motion", root.classList.contains("still") ? "off" : "on"); } catch (e) {}
      sync();
    });
  }
})();
