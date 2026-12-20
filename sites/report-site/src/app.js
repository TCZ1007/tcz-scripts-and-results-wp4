(function () {
  "use strict";
  var LANGS = ["en", "zh"];
  var root = document.documentElement;

  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }

  function article(lang) { return document.querySelector('article[data-lang="' + lang + '"]'); }

  /* ---------- table of contents + language switch ---------- */
  var tocList = document.querySelector(".toc ol");
  var tocSummary = document.querySelector(".toc summary");
  var current = null;
  var observer = null;

  function buildToc(lang) {
    var a = article(lang);
    tocList.innerHTML = "";
    tocSummary.textContent = a.getAttribute("data-toc-label");
    a.querySelectorAll("section[data-key], .part-title").forEach(function (el) {
      var li = document.createElement("li");
      if (el.classList.contains("part-title")) {
        li.className = "part"; li.textContent = el.querySelector("span").textContent;
      } else {
        var link = document.createElement("a");
        link.href = "#" + el.id; link.textContent = el.getAttribute("data-short") || el.querySelector("h2").textContent;
        link.setAttribute("data-key", el.getAttribute("data-key"));
        li.appendChild(link);
      }
      tocList.appendChild(li);
    });
    if (observer) observer.disconnect();
    if ("IntersectionObserver" in window) {
      observer = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (en.isIntersecting) markActive(en.target.getAttribute("data-key"));
        });
      }, { rootMargin: "-15% 0px -75% 0px" });
      a.querySelectorAll("section[data-key]").forEach(function (s) { observer.observe(s); });
    }
  }
  function markActive(key) {
    tocList.querySelectorAll("a").forEach(function (l) { l.classList.toggle("active", l.getAttribute("data-key") === key); });
  }
  function activeKey() {
    var best = null;
    var secs = article(current).querySelectorAll("section[data-key]");
    for (var i = 0; i < secs.length; i++) {
      if (secs[i].getBoundingClientRect().top < window.innerHeight * 0.3) best = secs[i].getAttribute("data-key");
    }
    return best;
  }
  function setLang(lang, keepPlace) {
    var key = keepPlace && current ? activeKey() : null;
    current = lang;
    LANGS.forEach(function (l) { article(l).hidden = l !== lang; });
    root.lang = lang === "zh" ? "zh-CN" : "en";
    document.querySelectorAll(".lang button").forEach(function (b) {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-set-lang") === lang));
    });
    buildToc(lang);
    store("vamr-report-lang", lang);
    if (key) {
      var target = document.getElementById(lang + "-" + key);
      if (target) { target.scrollIntoView(); history.replaceState(null, "", "#" + target.id); }
    }
  }
  document.querySelectorAll(".lang button").forEach(function (b) {
    b.addEventListener("click", function () { setLang(b.getAttribute("data-set-lang"), true); });
  });

  function fromHash() {
    var m = /^#(en|zh)-([a-z0-9-]+)$/.exec(location.hash);
    if (!m) return false;
    if (m[1] !== current) setLang(m[1], false);
    var t = document.getElementById(m[1] + "-" + m[2]);
    if (t) t.scrollIntoView();
    return true;
  }
  window.addEventListener("hashchange", fromHash);

  var initial = store("vamr-report-lang");
  if (LANGS.indexOf(initial) < 0) initial = (navigator.language || "").toLowerCase().indexOf("zh") === 0 ? "zh" : "en";
  setLang(initial, false);
  fromHash();
  var tocBox = document.querySelector(".toc");
  if (window.matchMedia("(max-width: 960px)").matches) tocBox.removeAttribute("open");
  tocList.addEventListener("click", function (e) {
    if (e.target.tagName === "A" && window.matchMedia("(max-width: 960px)").matches) tocBox.removeAttribute("open");
  });

  /* ---------- error slider: real renders, both languages in sync ---------- */
  var sliders = document.querySelectorAll(".compare");
  function setLevel(i) {
    sliders.forEach(function (c) {
      var d = JSON.parse(c.getAttribute("data-levels"))[i];
      c.querySelector("input").value = i;
      c.querySelector("output").textContent = d.label;
      c.querySelector("input").setAttribute("aria-valuetext", d.label);
      ["fixed", "so3"].forEach(function (a) {
        var f = c.querySelector('[data-arm="' + a + '"]');
        f.querySelectorAll("img").forEach(function (im, k) { im.hidden = k !== i; });
        f.querySelector("b").textContent = d[a] + " dB";
      });
    });
  }
  sliders.forEach(function (c) { c.querySelector("input").addEventListener("input", function (e) { setLevel(Number(e.target.value)); }); });
  if (sliders.length) setLevel(Number(sliders[0].querySelector("input").value));
})();
