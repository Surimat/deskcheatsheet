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

  function bindNavDropdowns() {
    var dropdowns = document.querySelectorAll("[data-nav-dropdown]");
    if (!dropdowns.length) return;

    function closeAll(except) {
      dropdowns.forEach(function (dd) {
        if (dd === except) return;
        dd.classList.remove("is-open");
        var b = dd.querySelector("[data-nav-dropdown-btn]");
        if (b) b.setAttribute("aria-expanded", "false");
      });
    }

    dropdowns.forEach(function (dd) {
      var btn = dd.querySelector("[data-nav-dropdown-btn]");
      if (!btn) return;
      btn.addEventListener("click", function (ev) {
        ev.stopPropagation();
        var willOpen = !dd.classList.contains("is-open");
        closeAll(dd);
        dd.classList.toggle("is-open", willOpen);
        btn.setAttribute("aria-expanded", willOpen ? "true" : "false");
      });
    });

    document.addEventListener("click", function (ev) {
      var inside = false;
      dropdowns.forEach(function (dd) {
        if (dd.contains(ev.target)) inside = true;
      });
      if (!inside) closeAll(null);
    });

    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") closeAll(null);
    });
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
    var submitBtn = document.getElementById("contact-submit") || (form ? form.querySelector('button[type="submit"]') : null);
    if (!form || !status) return;

    function showStatus(message, isError) {
      status.textContent = message;
      status.classList.remove("form-status--error");
      if (isError) status.classList.add("form-status--error");
      status.classList.add("is-visible");
    }

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();

      var nameEl = document.getElementById("contact-name");
      var emailEl = document.getElementById("contact-email");
      var topicEl = document.getElementById("contact-topic");
      var messageEl = document.getElementById("contact-message");
      var hpEl = document.getElementById("contact-company-website");

      var payload = {
        name: nameEl ? nameEl.value.trim() : "",
        email: emailEl ? emailEl.value.trim() : "",
        topic: topicEl ? topicEl.value.trim() : "",
        message: messageEl ? messageEl.value.trim() : "",
        company_website: hpEl ? hpEl.value : "",
      };

      if (!payload.name || !payload.email || !payload.topic || !payload.message) {
        showStatus("Please fill in your name, email, topic, and message before sending.", true);
        return;
      }

      if (payload.message.length > 3000) {
        showStatus("Please keep your message under 3,000 characters.", true);
        return;
      }

      var origLabel = submitBtn ? submitBtn.textContent : "Send Message";
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Sending...";
      }
      status.classList.remove("is-visible", "form-status--error");

      fetch("/api/contact", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify(payload),
      })
        .then(function (resp) {
          return resp
            .json()
            .catch(function () {
              return { ok: false, error: "Unexpected server response." };
            })
            .then(function (data) {
              return { ok: resp.ok && data && data.ok === true, data: data };
            });
        })
        .then(function (result) {
          if (result.ok) {
            showStatus(
              "Thank you! Your message has been sent successfully. We typically reply within 1–2 business days.",
              false
            );
            form.reset();
          } else {
            var errMsg =
              (result.data && result.data.error) ||
              "Could not send your message right now. Please check your details and try again.";
            showStatus(errMsg, true);
          }
        })
        .catch(function () {
          showStatus("Network error while sending your message. Please try again in a moment.", true);
        })
        .finally(function () {
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = origLabel;
          }
        });
    });
  }

  function bindPrintButtons() {
    var printBtns = document.querySelectorAll("[data-print-article]");
    printBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        window.print();
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    bindNavDropdowns();
    bindMobileMenu();
    bindHomeDirectoryFilter();
    bindCopyButtons();
    bindPrintButtons();
    bindContactForm();
    loadSearchIndex().then(bindHeaderSearch);
  });
})();
