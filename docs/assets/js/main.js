/* ==========================================================================
   Pix — Rounded editorial landing page script
   - Always dark theme (midnight chart snippets)
   - Copy-to-clipboard with live feedback
   - Scroll-triggered pop-up reveal (once) for gallery cards
   - Fullscreen chart viewer scaling from card, with Show code toggle
   ========================================================================== */

(function () {
  "use strict";

  const live = document.getElementById("status-live");
  const reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function announce(msg) {
    if (live) live.textContent = msg;
  }

  // Exact executable snippets verified with pixcharts==0.4.0 from PyPI
  const DATA_BASE = "https://tirth-byte.github.io/pixcharts/assets/data";

  function snippetFor(key) {
    const theme = "midnight";
    switch (key) {
      case "nfhs5_tfr":
        return `import pandas as pd
import pix as px

# Dataset: ${DATA_BASE}/nfhs5_tfr.csv
data = pd.read_csv("nfhs5_tfr.csv")
data["state"] = data["state"].replace({"NCT Delhi": "Delhi"})

chart = px.map(
    data,
    region="india",
    theme="${theme}",
    title="Total Fertility Rate in India (2019–21)",
    subtitle="Children per woman · India overall: 2.0",
    source="Source: NFHS-5 (2019–21), MoHFW & IIPS, Gov. of India",
    unit="Births / woman",
    cmap="YlGnBu",
    vmin=1.0,
    vmax=3.0,
    show_labels=False,
    figsize=(10.0, 10.0),
)
chart.save("nfhs5_tfr.png", dpi=128)`;

      case "nfhs5_literacy":
        return `import pandas as pd
import pix as px

# Dataset: ${DATA_BASE}/nfhs5_women_literacy.csv
data = pd.read_csv("nfhs5_women_literacy.csv")
data["state"] = data["state"].replace({"NCT Delhi": "Delhi"})

chart = px.map(
    data,
    region="india",
    theme="${theme}",
    title="Women's Literacy in India (2019–21)",
    subtitle="Percent literate · India overall: 71.5%",
    source="Source: NFHS-5 (2019–21), MoHFW & IIPS, Gov. of India",
    unit="Percent (%)",
    cmap="YlGn",
    vmin=50.0,
    vmax=100.0,
    show_labels=False,
    figsize=(10.0, 10.0),
)
chart.save("nfhs5_literacy.png", dpi=128)`;

      case "wb_gdp_treemap":
        return `import pandas as pd
import pix as px

# Dataset: ${DATA_BASE}/wb_gdp_2024.csv
gdp = pd.read_csv("wb_gdp_2024.csv")
gdp["country"] = gdp["country"].replace({
    "Russian Federation": "Russia",
    "Korea, Rep.": "South Korea",
    "United Kingdom": "UK",
    "United States": "USA",
})
regions = sorted(gdp["region"].unique())
reg_id = {r: f"r_{i}" for i, r in enumerate(regions)}

chart = px.hierarchy(
    ids=["world"] + list(reg_id.values()) + [f"c_{i}" for i in range(len(gdp))],
    labels=["Top 12 Economies"] + regions + gdp["country"].tolist(),
    parents=[None] + ["world"] * len(regions) + [reg_id[r] for r in gdp["region"]],
    values=[0] * (1 + len(regions)) + (gdp["value"] / 1e12).round(2).tolist(),
    type="treemap",
    presentation="editorial",
    value_format=lambda v: f"\${v:.1f}T",
    title="Top 12 Economies by GDP (2024)",
    subtitle="Current US dollars · grouped by World Bank region",
    source="World Bank Open Data (NY.GDP.MKTP.CD, 2024), CC BY 4.0",
    theme="${theme}",
    figsize=(10.5, 8.2),
)
chart.save("wb_gdp_treemap.png", dpi=140)`;

      case "wb_pop_sunburst":
        return `import pandas as pd
import pix as px

# Dataset: ${DATA_BASE}/wb_pop_2024.csv
pop = pd.read_csv("wb_pop_2024.csv")
pop["country"] = pop["country"].replace({
    "Russian Federation": "Russia",
    "United States": "USA",
})
regions = sorted(pop["region"].unique())
reg_id = {r: f"r_{i}" for i, r in enumerate(regions)}

chart = px.hierarchy(
    ids=["world"] + list(reg_id.values()) + [f"c_{i}" for i in range(len(pop))],
    labels=["Top 12"] + regions + pop["country"].tolist(),
    parents=[None] + ["world"] * len(regions) + [reg_id[r] for r in pop["region"]],
    values=[0] * (1 + len(regions)) + (pop["value"] / 1e6).round(1).tolist(),
    type="sunburst",
    presentation="editorial",
    value_format=lambda v: f"{v/1000:.2f}B" if v >= 1000 else f"{v:.0f}M",
    center_text="Top 12",
    title="World Population: Top 12 Countries (2024)",
    subtitle="Grouped by World Bank region · millions / billions",
    source="World Bank Open Data (SP.POP.TOTL, 2024), CC BY 4.0",
    theme="${theme}",
    figsize=(9.6, 8.6),
)
chart.save("wb_pop_sunburst.png", dpi=140)`;

      case "union_budget":
        return `import pandas as pd
import pix as px

# Dataset: ${DATA_BASE}/union_budget_2026_27_be.csv
budget = pd.read_csv("union_budget_2026_27_be.csv")

chart = px.flow(
    sources=budget["source"].tolist(),
    targets=budget["target"].tolist(),
    values=budget["value_pct"].tolist(),
    title="India Union Budget 2026–27 (Budget Estimates)",
    subtitle="% of total budget · Source: Budget at a Glance 2026–27 (BE), MoF",
    value_format=lambda v: f"{v:.0f}%",
    node_gap=0.052,
    curvature=0.48,
    theme="${theme}",
    figsize=(11.0, 6.8),
)
chart.save("union_budget_2026_27.png", dpi=150)`;

      case "wb_world_gdp_flow":
        return `import pandas as pd
import pix as px

# Dataset: ${DATA_BASE}/wb_gdp_2024.csv
gdp = pd.read_csv("wb_gdp_2024.csv")
gdp["country"] = gdp["country"].replace({
    "Russian Federation": "Russia",
    "Korea, Rep.": "South Korea",
    "United Kingdom": "UK",
    "United States": "USA",
})

chart = px.flow(
    sources=gdp["country"].tolist(),
    targets=gdp["region"].tolist(),
    values=(gdp["value"] / 1e12).round(2).tolist(),
    title="Top 12 Economies by Region (2024)",
    subtitle="GDP in current US$ trillions · World Bank Open Data (2024), CC BY 4.0",
    value_format=lambda v: f"\${v:.1f}T",
    theme="${theme}",
    figsize=(10.8, 8.0),
)
chart.save("wb_world_gdp_flow.png", dpi=150)`;

      default:
        return "";
    }
  }

  async function copyText(text, btn) {
    if (!text) return;
    let ok = false;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      try {
        await navigator.clipboard.writeText(text);
        ok = true;
      } catch {}
    }
    if (!ok) {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try { ok = document.execCommand("copy"); } catch {}
      document.body.removeChild(ta);
    }
    if (ok && btn) {
      const labelEl = btn.querySelector("span") || btn;
      const orig = btn.getAttribute("data-orig-label") || labelEl.textContent.trim();
      btn.setAttribute("data-orig-label", orig);
      btn.classList.add("is-copied");
      labelEl.textContent = "Copied";
      announce("Copied to clipboard.");
      clearTimeout(btn._copyTimer);
      btn._copyTimer = setTimeout(() => {
        btn.classList.remove("is-copied");
        labelEl.textContent = orig;
      }, 1600);
    }
  }

  // 1. Static copy controls
  document.querySelectorAll("[data-copy]").forEach((btn) => {
    btn.addEventListener("click", () => copyText(btn.getAttribute("data-copy") || "", btn));
  });

  // 2. Seamless marquee builder (always >= viewport width, recalculates on resize)
  const GAP_PX = 24;
  const marquees = Array.from(document.querySelectorAll(".marquee")).map((el) => {
    const track = el.querySelector(".marquee-track");
    const groups = el.querySelectorAll(".marquee-group");
    const primary = groups[0];
    const clone = groups[1];
    const baseCards = primary ? Array.from(primary.children).map((node) => node.cloneNode(true)) : [];
    return { el, track, primary, clone, baseCards };
  });

  function bindZoomButtons(scope) {
    scope.querySelectorAll(".zoom-btn").forEach((btn) => {
      if (btn._zoomBound) return;
      btn._zoomBound = true;
      btn.addEventListener("click", () => openLightbox(btn));
    });
  }

  function layoutMarquees() {
    const vw = window.innerWidth || document.documentElement.clientWidth || 1440;
    marquees.forEach(({ el, track, primary, clone, baseCards }) => {
      if (!track || !primary || !clone || !baseCards.length) return;

      // Reset to single base set
      primary.innerHTML = "";
      baseCards.forEach((tpl) => {
        const card = tpl.cloneNode(true);
        card.classList.remove("reveal-pending");
        card.classList.add("is-visible");
        primary.appendChild(card);
      });

      if (reducedMotion) {
        clone.innerHTML = "";
        track.style.removeProperty("--marquee-shift");
        bindZoomButtons(primary);
        return;
      }

      // Repeat base set until one set is at least viewport width + one card buffer
      const firstCardWidth = primary.firstElementChild
        ? primary.firstElementChild.getBoundingClientRect().width
        : 300;
      const minSetWidth = vw + firstCardWidth;
      let safety = 0;
      while (primary.scrollWidth < minSetWidth && safety < 12) {
        baseCards.forEach((tpl) => {
          const card = tpl.cloneNode(true);
          card.classList.remove("reveal-pending");
          card.classList.add("is-visible");
          primary.appendChild(card);
        });
        safety += 1;
      }

      // Duplicate that full set once for seamless looping
      clone.innerHTML = "";
      Array.from(primary.children).forEach((card) => {
        const dup = card.cloneNode(true);
        const btn = dup.querySelector(".zoom-btn");
        if (btn) btn.tabIndex = -1;
        dup.querySelectorAll("img").forEach((im) => im.setAttribute("alt", ""));
        clone.appendChild(dup);
      });

      // Exact single-set shift including trailing 24px gap
      const shiftPx = primary.scrollWidth + GAP_PX;
      track.style.setProperty("--marquee-shift", `-${shiftPx}px`);
      // Keep constant comfortable visual speed (~36px/s row 1, ~32px/s row 2)
      const speed = el.classList.contains("marquee--right") ? 32 : 36;
      track.style.setProperty("--marquee-duration", `${Math.max(24, shiftPx / speed).toFixed(1)}s`);

      bindZoomButtons(primary);
      bindZoomButtons(clone);
    });
  }

  // Mobile browser chrome changes viewport height during scrolling.
  // Rebuild only when the layout width actually changes.
  let lastLayoutWidth = window.innerWidth || document.documentElement.clientWidth;
  let resizeRaf = 0;
  window.addEventListener("resize", () => {
    cancelAnimationFrame(resizeRaf);
    resizeRaf = requestAnimationFrame(() => {
      const width = window.innerWidth || document.documentElement.clientWidth;
      if (width === lastLayoutWidth) return;
      lastLayoutWidth = width;
      layoutMarquees();
    });
  });

  // 3. Fullscreen chart viewer with Show code toggle (closed by default)
  const lightbox = document.getElementById("lightbox");
  const lbImg = document.getElementById("lightbox-img");
  const lbCap = document.getElementById("lightbox-caption");
  const lbAttrib = document.getElementById("lightbox-attrib");
  const lbClose = document.getElementById("lightbox-close");
  const lbCodeToggle = document.getElementById("lightbox-code-toggle");
  const lbCodeCopy = document.getElementById("lightbox-code-copy");
  const lbCodePanel = document.getElementById("lightbox-code-panel");
  const lbCode = document.getElementById("lightbox-code");
  let lastTrigger = null;
  let currentKey = "";
  let closeTimer = null;

  function pickVisibleImage(trigger) {
    return trigger.querySelector("img");
  }

  function resetCodePanel() {
    if (lbCodePanel) lbCodePanel.hidden = true;
    if (lbCodeCopy) lbCodeCopy.hidden = true;
    if (lbCodeToggle) {
      lbCodeToggle.setAttribute("aria-expanded", "false");
      lbCodeToggle.textContent = "Show code";
    }
  }

  function openLightbox(trigger) {
    if (!lightbox || !lbImg) return;
    const img = pickVisibleImage(trigger);
    if (!img) return;
    clearTimeout(closeTimer);
    closeTimer = null;
    lastTrigger = trigger;
    currentKey = trigger.getAttribute("data-chart-key") || "";

    resetCodePanel();
    const fromRect = img.getBoundingClientRect();
    lbImg.src = img.currentSrc || img.src;
    lbImg.alt = img.alt || "";
    if (lbCap) lbCap.textContent = trigger.getAttribute("data-zoom-caption") || img.alt || "";
    if (lbAttrib) lbAttrib.textContent = trigger.getAttribute("data-zoom-attrib") || "";
    if (lbCode) lbCode.textContent = snippetFor(currentKey);
    if (lbCodeToggle) lbCodeToggle.hidden = !currentKey;

    lightbox.hidden = false;
    document.body.style.overflow = "hidden";

    if (reducedMotion || fromRect.width === 0) {
      lbImg.style.transform = "none";
      requestAnimationFrame(() => lightbox.classList.add("is-open"));
    } else {
      const toRect = lbImg.getBoundingClientRect();
      const dx = fromRect.left + fromRect.width / 2 - (toRect.left + toRect.width / 2);
      const dy = fromRect.top + fromRect.height / 2 - (toRect.top + toRect.height / 2);
      const scale = Math.max(0.2, Math.min(1, fromRect.width / Math.max(toRect.width, 1)));
      lbImg.style.transition = "none";
      lbImg.style.transform = `translate(${dx}px, ${dy}px) scale(${scale})`;
      lbImg.getBoundingClientRect();
      lbImg.style.transition = "transform 280ms ease-out, opacity 240ms ease-out";
      requestAnimationFrame(() => {
        lightbox.classList.add("is-open");
        lbImg.style.transform = "translate(0, 0) scale(1)";
      });
    }

    if (lbClose) lbClose.focus();
  }

  function closeLightbox() {
    if (!lightbox || lightbox.hidden || closeTimer !== null) return;
    lightbox.classList.remove("is-open");
    if (!reducedMotion && lbImg) lbImg.style.transform = "scale(0.94)";
    const triggerToFocus = lastTrigger;
    lastTrigger = null;
    closeTimer = setTimeout(() => {
      closeTimer = null;
      lightbox.hidden = true;
      document.body.style.overflow = "";
      resetCodePanel();
      if (lbImg) {
        lbImg.src = "";
        lbImg.style.transform = "";
      }
      const target = triggerToFocus?.isConnected ? triggerToFocus :
        Array.from(document.querySelectorAll(".zoom-btn")).find((btn) =>
          btn.getAttribute("data-chart-key") === currentKey && btn.tabIndex >= 0);
      if (target) target.focus({ preventScroll: true });
    }, reducedMotion ? 160 : 220);
  }

  if (lbCodeToggle) {
    lbCodeToggle.addEventListener("click", () => {
      const open = lbCodeToggle.getAttribute("aria-expanded") === "true";
      lbCodeToggle.setAttribute("aria-expanded", String(!open));
      lbCodeToggle.textContent = open ? "Show code" : "Hide code";
      if (lbCodePanel) lbCodePanel.hidden = open;
      if (lbCodeCopy) lbCodeCopy.hidden = open;
      if (!open && lbCode) lbCode.textContent = snippetFor(currentKey);
    });
  }

  if (lbCodeCopy) {
    lbCodeCopy.addEventListener("click", () => {
      copyText(lbCode ? lbCode.textContent || "" : "", lbCodeCopy);
    });
  }

  // Build marquees immediately so both rows are full from frame 0
  layoutMarquees();

  bindZoomButtons(document);
  if (lbClose) lbClose.addEventListener("click", closeLightbox);
  if (lightbox) {
    lightbox.addEventListener("click", (e) => {
      if (e.target === lightbox || e.target.classList.contains("lightbox-stage")) closeLightbox();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (!lightbox || lightbox.hidden) return;
    if (e.key === "Escape") closeLightbox();
    if (e.key === "Tab") {
      const controls = Array.from(lightbox.querySelectorAll("button:not([hidden]):not([disabled])"));
      const first = controls[0];
      const last = controls[controls.length - 1];
      if (!first) return;
      if (!lightbox.contains(document.activeElement) ||
          (e.shiftKey && document.activeElement === first) ||
          (!e.shiftKey && document.activeElement === last)) {
        e.preventDefault();
        (e.shiftKey ? last : first).focus();
      }
    }
  });
})();
