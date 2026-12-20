/* Shared behaviour for the project pages, see hostbar.css.
   1. Pulls the personal site's colours and fonts from js/config.js when it can be found, so these pages follow the site's theme.
   2. Gives the name in the top bar the same emoji hover as the site.
   3. Points the link at the top right to the page of the site that the visitor saw last. The site records that page
      (js/nav.js), because these pages often open in a new tab and the site sends no referrer. Without a record the
      link keeps the address it already has.
   Nothing here is needed for the pages to work, so each part quietly does nothing when its pieces are missing. */
(function () {
  "use strict";

  function siteConfigUrl() {
    var meta = document.querySelector('meta[name="site-config"]');
    if (meta && meta.content) return meta.content;
    var c = window.HOSTBAR_CONFIG || window.PORTAL_CONFIG || {};
    return c.siteConfigJs || "";
  }

  function applySite(site) {
    var root = document.documentElement;
    if (site.colors) Object.keys(site.colors).forEach(function (k) { root.style.setProperty(k, site.colors[k]); });
    if (site.fonts) {
      if (site.fonts.sans) root.style.setProperty("--font-sans", site.fonts.sans);
      if (site.fonts.mono) root.style.setProperty("--font-mono", site.fonts.mono);
    }
    var link = document.getElementById("site-link");
    if (link && site.avatarEmojis && site.avatarEmojis.length) emojiHover(link, site.avatarEmojis);
  }

  function emojiHover(link, emojis) {
    var idx = 0, timer = null, press = null, showing = false, orig = "";
    function show() { if (!showing) return; link.textContent = emojis[idx % emojis.length]; idx++; }
    function start() {
      if (showing) return;
      orig = link.textContent; showing = true; idx = 0;
      link.style.display = "inline-block";
      link.style.minWidth = link.getBoundingClientRect().width + "px";
      show(); timer = setInterval(show, 420);
    }
    function stop() { if (!showing) return; showing = false; clearInterval(timer); link.textContent = orig; }
    link.addEventListener("mouseenter", start);
    link.addEventListener("mouseleave", stop);
    link.addEventListener("focus", start);
    link.addEventListener("blur", stop);
    link.addEventListener("touchstart", function () { press = setTimeout(start, 400); }, { passive: true });
    link.addEventListener("touchend", function () { clearTimeout(press); setTimeout(stop, 800); });
  }

  function lastPage() {
    var link = document.querySelector(".top .back");
    var last = null;
    if (!link) return;
    try { last = JSON.parse(window.localStorage.getItem("site:last-page") || "null"); } catch (e) { return; }
    if (!last || typeof last.url !== "string" || !/^\/(?!\/)/.test(last.url) || typeof last.label !== "string") return;
    link.href = last.url;
    link.textContent = last.label.slice(0, 24) || "Back";
    link.hidden = false;
  }

  function init() {
    lastPage();
    // the site's config declares `const SITE`, which is visible by name but is not a property of window
    if (typeof SITE !== "undefined") return applySite(SITE);
    var url = siteConfigUrl();
    if (!url) return;
    var s = document.createElement("script");
    // the site caches its own files for a year, so ask for a copy that is at most an hour old
    s.src = url + (url.indexOf("?") < 0 ? "?" : "&") + "hb=" + Math.floor(Date.now() / 3600000);
    s.onload = function () { if (typeof SITE !== "undefined") applySite(SITE); };
    document.head.appendChild(s);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
})();
