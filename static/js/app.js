document.addEventListener("htmx:configRequest", (event) => {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  if (csrfMeta && event.detail.verb !== "get") {
    event.detail.headers["X-CSRFToken"] = csrfMeta.getAttribute("content");
  }
});

document.addEventListener("htmx:confirm", (event) => {
  const trigger = event.target;
  if (!trigger || !trigger.hasAttribute("hx-confirm")) {
    return;
  }
  event.preventDefault();
  window.dispatchEvent(
    new CustomEvent("open-confirm-modal", {
      detail: {
        title: trigger.dataset.confirmTitle || "Confirm action",
        message: event.detail.question || "Are you sure you want to continue?",
        confirmLabel: trigger.dataset.confirmLabel || "Confirm",
        variant: trigger.dataset.confirmVariant || "danger",
        triggerEl: trigger,
        onConfirm: () => event.detail.issueRequest(true),
      },
    }),
  );
});

document.addEventListener("alpine:init", () => {
  Alpine.data("toastManager", () => ({
    toasts: [],
    nextId: 1,

    init() {
      window.addEventListener("showToast", (event) => this.addToast(event.detail));
      window.addEventListener("showtoast", (event) => this.addToast(event.detail));
    },

    addToast(detail) {
      const payload = typeof detail === "string" ? { message: detail, level: "info" } : detail || {};
      if (!payload.message) {
        return;
      }
      const id = this.nextId++;
      this.toasts.push({
        id,
        message: payload.message,
        level: payload.level || "info",
      });
      setTimeout(() => this.dismiss(id), 5000);
    },

    dismiss(id) {
      this.toasts = this.toasts.filter((toast) => toast.id !== id);
    },
  }));

  Alpine.data("confirmModal", () => ({
    open: false,
    title: "Confirm action",
    message: "",
    confirmLabel: "Confirm",
    variant: "danger",
    onConfirm: null,
    triggerEl: null,

    init() {
      window.addEventListener("open-confirm-modal", (event) => this.show(event.detail));
    },

    show(detail) {
      const data = detail || {};
      const active = document.activeElement;
      this.title = data.title || "Confirm action";
      this.message = data.message || "";
      this.confirmLabel = data.confirmLabel || "Confirm";
      this.variant = data.variant || "danger";
      this.onConfirm = data.onConfirm || null;
      this.triggerEl = data.triggerEl || (active && active !== document.body ? active : null);
      this.open = true;
      this.$nextTick(() => {
        requestAnimationFrame(() => {
          this.focusCancelButton();
        });
      });
    },

    focusCancelButton() {
      const button = this.$refs.cancelButton;
      if (!this.open || !button) {
        return;
      }
      button.focus();
      if (document.activeElement !== button) {
        requestAnimationFrame(() => {
          if (this.open && this.$refs.cancelButton) {
            this.$refs.cancelButton.focus();
          }
        });
      }
    },

    trapFocus(event) {
      if (!this.open || !this.$refs.dialogPanel) {
        return;
      }
      const focusable = Array.from(
        this.$refs.dialogPanel.querySelectorAll(
          'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
        ),
      ).filter((el) => el.offsetParent !== null);
      if (focusable.length === 0) {
        return;
      }
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const currentIndex = focusable.indexOf(document.activeElement);
      if (event.shiftKey) {
        if (currentIndex <= 0) {
          last.focus();
        } else {
          focusable[currentIndex - 1].focus();
        }
      } else if (currentIndex === -1 || currentIndex >= focusable.length - 1) {
        first.focus();
      } else {
        focusable[currentIndex + 1].focus();
      }
    },

    confirm() {
      const callback = this.onConfirm;
      this.close();
      if (typeof callback === "function") {
        callback();
      }
    },

    close() {
      const trigger = this.triggerEl;
      this.open = false;
      this.onConfirm = null;
      this.triggerEl = null;
      if (trigger && trigger.isConnected && typeof trigger.focus === "function") {
        trigger.focus();
      }
    },
  }));
});
