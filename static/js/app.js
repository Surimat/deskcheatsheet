/* DeskCheatSheet — Client-side Title Search, Category Filter, Mobile Nav, Copy Buttons */
(function () {
  "use strict";

  function loadSearchIndex() {
    var inlineEl = document.getElementById("dcs-search-index");
    if (inlineEl && inlineEl.textContent) {
      try {
        return Promise.resolve(JSON.parse(inlineEl.textContent));
      } catch (e) {
        // Fallback to fetch below
      }
    }
    return fetch("/search-index.json")
      .then(function (r) {
        return r.ok ? r.json() : [];
      })
      .catch(function () {
        return [];
      });
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function bindHeaderSearch(items) {
    var inputs = document.querySelectorAll("[data-search-input]");
    inputs.forEach(function (input) {
      var wrap = input.closest("[data-search-root]");
      var resultsBox = wrap ? wrap.querySelector("[data-search-results]") : null;
      if (!resultsBox) return;

      function render(query) {
        var q = query.trim().toLowerCase();
        if (!q) {
          resultsBox.classList.remove("is-open");
          resultsBox.innerHTML = "";
          return;
        }
        var matches = items.filter(function (item) {
          var haystack = (
            item.title +
            " " +
            item.category_label +
            " " +
            (item.keywords || "")
          ).toLowerCase();
          return haystack.indexOf(q) !== -1;
        });

        if (matches.length === 0) {
          resultsBox.innerHTML =
            '<div class="search-empty">No cheat sheets matched &ldquo;' +
            escapeHtml(query.trim()) +
            "&rdquo;.</div>";
          resultsBox.classList.add("is-open");
          return;
        }

        resultsBox.innerHTML = matches
          .slice(0, 8)
          .map(function (item) {
            return (
              '<a class="search-result-item" href="' +
              escapeHtml(item.url) +
              '">' +
              '<span class="search-result-title">' +
              escapeHtml(item.title) +
              "</span>" +
              '<span class="search-result-meta">' +
              escapeHtml(item.category_label) +
              " &middot; " +
              escapeHtml(item.reading_time) +
              "</span></a>"
            );
          })
          .join("");
        resultsBox.classList.add("is-open");
      }

      input.addEventListener("input", function () {
        render(input.value);
      });

      input.addEventListener("focus", function () {
        if (input.value.trim()) render(input.value);
      });

      document.addEventListener("click", function (ev) {
        if (wrap && !wrap.contains(ev.target)) {
          resultsBox.classList.remove("is-open");
        }
      });

      input.addEventListener("keydown", function (ev) {
        if (ev.key === "Escape") {
          resultsBox.classList.remove("is-open");
          input.blur();
        }
      });
    });

    // Global "/" shortcut focuses the visible header search bar
    document.addEventListener("keydown", function (ev) {
      if (
        ev.key === "/" &&
        document.activeElement &&
        !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)
      ) {
        var desktopInput = document.querySelector(".header-search [data-search-input]");
        if (desktopInput && desktopInput.offsetParent !== null) {
          ev.preventDefault();
          desktopInput.focus();
        }
      }
    });
  }

  function bindHomeDirectoryFilter() {
    var heroInput = document.getElementById("home-filter-search");
    var filterBtns = document.querySelectorAll("[data-category-filter]");
    var cards = document.querySelectorAll("[data-directory-card]");
    var emptyNotice = document.getElementById("directory-empty");
    if (!cards.length) return;

    var activeCategory = "all";

    function applyFilters() {
      var q = heroInput ? heroInput.value.trim().toLowerCase() : "";
      var visible = 0;

      cards.forEach(function (card) {
        var cat = card.getAttribute("data-category") || "";
        var topicCat = card.getAttribute("data-topic-category") || "";
        var title = (card.getAttribute("data-title") || "").toLowerCase();
        var catOk =
          activeCategory === "all" ||
          cat === activeCategory ||
          (topicCat && topicCat === activeCategory);
        var textOk = !q || title.indexOf(q) !== -1;
        var show = catOk && textOk;
        card.classList.toggle("is-hidden", !show);
        if (show) visible += 1;
      });

      if (emptyNotice) {
        emptyNotice.style.display = visible === 0 ? "block" : "none";
      }
    }

    filterBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        activeCategory = btn.getAttribute("data-category-filter") || "all";
        filterBtns.forEach(function (b) {
          b.classList.toggle("is-active", b === btn);
        });
        applyFilters();
      });
    });

    if (heroInput) {
      heroInput.addEventListener("input", applyFilters);
    }
  }

  function bindMobileMenu() {
    var btn = document.getElementById("mobile-menu-toggle");
    var drawer = document.getElementById("mobile-drawer");
    if (!btn || !drawer) return;

    btn.addEventListener("click", function () {
      var isOpen = drawer.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", isOpen ? "true" : "false");
    });
  }

  function bindCopyButtons() {
    var blocks = document.querySelectorAll(".prose pre");
    blocks.forEach(function (pre) {
      if (pre.parentElement && pre.parentElement.classList.contains("code-block-wrap")) {
        return;
      }
      var wrap = document.createElement("div");
      wrap.className = "code-block-wrap";
      pre.parentNode.insertBefore(wrap, pre);
      wrap.appendChild(pre);

      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "copy-btn";
      btn.textContent = "Copy";
      btn.addEventListener("click", function () {
        var text = pre.innerText || pre.textContent || "";
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(function () {
            btn.textContent = "Copied!";
            setTimeout(function () {
              btn.textContent = "Copy";
            }, 1500);
          });
        } else {
          var ta = document.createElement("textarea");
          ta.value = text;
          document.body.appendChild(ta);
          ta.select();
          document.execCommand("copy");
          document.body.removeChild(ta);
          btn.textContent = "Copied!";
          setTimeout(function () {
            btn.textContent = "Copy";
          }, 1500);
        }
      });
      wrap.appendChild(btn);
    });
  }

  function bindContactForm() {
    var form = document.getElementById("contact-form");
    var status = document.getElementById("contact-status");
    if (!form || !status) return;
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var name = (document.getElementById("contact-name").value || "").trim();
      var topic = (document.getElementById("contact-topic").value || "").trim();
      status.textContent =
        "Thanks" +
        (name ? ", " + name : "") +
        "! Your message about \"" +
        (topic || "DeskCheatSheet") +
        "\" has been recorded locally. For direct replies, email hello@deskcheatsheet.com.";
      status.classList.add("is-visible");
      form.reset();
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    bindMobileMenu();
    bindHomeDirectoryFilter();
    bindCopyButtons();
    bindContactForm();
    loadSearchIndex().then(bindHeaderSearch);
  });
})();
