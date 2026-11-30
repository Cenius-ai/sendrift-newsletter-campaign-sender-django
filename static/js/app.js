/* Sendrift client behaviour: password reveal, merge-tag insertion, live preview,
   and double-submit protection. No framework, no inline handlers, and no raw HTML
   sinks: server-rendered fragments are parsed in an inert document and adopted as nodes. */
(function () {
  "use strict";

  function getCookie(name) {
    var match = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
    return match ? decodeURIComponent(match[2]) : "";
  }

  /* Elements never expected in a preview fragment; pruned before adoption. */
  var FORBIDDEN_TAGS = ["script", "iframe", "object", "embed", "link", "style", "meta", "form"];

  /* Replace a container's children with a server-rendered fragment. The fragment is
     parsed by DOMParser into an inert document (nothing executes or loads there), any
     unexpected element is dropped, and only then are the nodes imported into the page. */
  function renderFragment(target, html) {
    var parsed = new DOMParser().parseFromString(html, "text/html");
    FORBIDDEN_TAGS.forEach(function (tag) {
      Array.prototype.forEach.call(parsed.querySelectorAll(tag), function (node) {
        node.parentNode.removeChild(node);
      });
    });
    var fragment = document.createDocumentFragment();
    var source = parsed.body ? parsed.body.childNodes : [];
    for (var i = 0; i < source.length; i += 1) {
      fragment.appendChild(document.importNode(source[i], true));
    }
    while (target.firstChild) {
      target.removeChild(target.firstChild);
    }
    target.appendChild(fragment);
  }

  /* ------------------------------------------------ password reveal */
  document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
    var input = document.getElementById(button.getAttribute("data-password-toggle"));
    if (!input) return;
    button.addEventListener("click", function () {
      var reveal = input.type === "password";
      input.type = reveal ? "text" : "password";
      button.textContent = reveal ? "Hide" : "Show";
      button.setAttribute("aria-pressed", reveal ? "true" : "false");
    });
  });

  /* ------------------------------------------------ merge tags at cursor */
  function insertAtCursor(field, snippet) {
    var start = field.selectionStart || 0;
    var end = field.selectionEnd || 0;
    var value = field.value;
    field.value = value.slice(0, start) + snippet + value.slice(end);
    var caret = start + snippet.length;
    field.focus();
    field.setSelectionRange(caret, caret);
    field.dispatchEvent(new Event("input", { bubbles: true }));
  }

  document.querySelectorAll("[data-merge-tag]").forEach(function (chip) {
    chip.addEventListener("click", function () {
      var scope = chip.closest("form") || document;
      var field = scope.querySelector("textarea");
      if (!field) return;
      insertAtCursor(field, chip.getAttribute("data-merge-tag"));
    });
  });

  /* ------------------------------------------------ message preview */
  function previewRequest(url, payload, csrf) {
    return fetch(url, {
      method: "POST",
      headers: { "X-CSRFToken": csrf, "X-Requested-With": "fetch" },
      body: payload,
      credentials: "same-origin"
    });
  }

  function setStatus(target, text) {
    var panel = target && target.closest(".panel");
    var status = panel ? panel.querySelector("[data-preview-status]") : null;
    if (status) status.textContent = text;
  }

  document.querySelectorAll("[data-preview-button]").forEach(function (button) {
    button.addEventListener("click", function () {
      var form = button.closest("form");
      var url = button.getAttribute("data-preview-url") || (form && form.dataset.previewUrl);
      var target = document.querySelector(
        button.getAttribute("data-preview-target") || "#preview-panel"
      );
      if (!url || !target) return;

      var payload = new FormData();
      if (form) {
        var bodyField = form.querySelector("textarea");
        var subjectField = form.querySelector("input[name='subject']");
        if (bodyField) payload.append("body", bodyField.value);
        if (subjectField) payload.append("subject", subjectField.value);
        if (form.dataset.templateId) payload.append("template", form.dataset.templateId);
      }

      button.disabled = true;
      setStatus(target, "Rendering…");
      previewRequest(url, payload, getCookie("csrftoken"))
        .then(function (response) {
          if (!response.ok) throw new Error("preview failed");
          return response.text();
        })
        .then(function (html) {
          renderFragment(target, html);
          setStatus(target, "Updated just now");
        })
        .catch(function () {
          setStatus(target, "Preview failed — try again.");
        })
        .finally(function () {
          button.disabled = false;
        });
    });
  });

  var composeForm = document.getElementById("compose-form");
  if (composeForm) {
    var templateSelect = composeForm.querySelector("#id_template");
    if (templateSelect) {
      templateSelect.addEventListener("change", function () {
        var target = document.querySelector("#preview-panel");
        var url = composeForm.dataset.previewUrl;
        if (!target || !url || !templateSelect.value) return;
        var payload = new FormData();
        payload.append("template", templateSelect.value);
        previewRequest(url, payload, getCookie("csrftoken"))
          .then(function (response) {
            return response.ok ? response.text() : null;
          })
          .then(function (html) {
            if (html) {
              renderFragment(target, html);
              setStatus(target, "Updated just now");
            }
          })
          .catch(function () {
            setStatus(target, "Preview failed — try again.");
          });
      });
    }
  }

  /* ---------------------------- confirmation + double-submit guard */
  document.querySelectorAll("form").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      var message = form.getAttribute("data-confirm");
      if (message && !window.confirm(message)) {
        event.preventDefault();
        return;
      }
      if (form.dataset.submitting === "true") {
        event.preventDefault();
        return;
      }
      form.dataset.submitting = "true";
      var submitter = form.querySelector("button[type='submit']");
      if (submitter) {
        submitter.setAttribute("aria-busy", "true");
        if (submitter.dataset.busyLabel) submitter.textContent = submitter.dataset.busyLabel;
      }
    });
  });
})();
