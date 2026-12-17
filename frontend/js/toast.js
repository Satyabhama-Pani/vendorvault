
(function () {
    "use strict";

    function showToast(message, type = "success") {
        let container = document.getElementById("toast-container");

        if (!container) {
            container = document.createElement("div");
            container.id = "toast-container";
            container.setAttribute("aria-live", "polite");
            container.setAttribute("aria-atomic", "false");
            document.body.appendChild(container);
        }

        const allowedTypes = ["success", "error", "warning", "info"];
        const safeType = allowedTypes.includes(type) ? type : "success";

        const toast = document.createElement("div");
        toast.className = `toast toast-${safeType}`;
        toast.setAttribute("role", "status");
        toast.textContent = String(message ?? "");

        container.appendChild(toast);

        setTimeout(() => {
            toast.classList.add("toast-hide");

            setTimeout(() => {
                toast.remove();

                if (container.children.length === 0) {
                    container.remove();
                }
            }, 300);

        }, 3000);
    }

    function showConfirm(message, options = {}) {
        return new Promise((resolve) => {
            const previousActiveElement = document.activeElement;
            const previousOverflow = document.body.style.overflow;

            const variant =
                options.confirmVariant === "approve" ? "approve" : "delete";

            const overlay = document.createElement("div");
            overlay.className = "confirm-overlay";
            overlay.setAttribute("role", "presentation");

            overlay.innerHTML = `
                <div class="confirm-modal"
                     role="dialog"
                     aria-modal="true"
                     aria-labelledby="confirm-title"
                     aria-describedby="confirm-message">

                    <h3 id="confirm-title"></h3>

                    <p class="confirm-message"></p>

                    <div class="confirm-actions">
                        <button type="button" class="confirm-cancel">
                            Cancel
                        </button>

                        <button type="button" class="confirm-action">
                        </button>
                    </div>
                </div>
            `;

            const title = overlay.querySelector("#confirm-title");
            const messageElement = overlay.querySelector(".confirm-message");
            const cancelButton = overlay.querySelector(".confirm-cancel");
            const confirmButton = overlay.querySelector(".confirm-action");

            title.textContent = options.title || "Confirm Deletion";
            messageElement.textContent = String(message ?? "");

            confirmButton.textContent =
                options.confirmText || "Delete";

            confirmButton.classList.add(`confirm-${variant}`);

            document.body.appendChild(overlay);
            document.body.style.overflow = "hidden";

            let isClosed = false;

            function close(result) {
                if (isClosed) return;

                isClosed = true;

                document.removeEventListener("keydown", handleEscape);
                overlay.remove();
                document.body.style.overflow = previousOverflow;

                if (
                    previousActiveElement instanceof HTMLElement &&
                    previousActiveElement.isConnected
                ) {
                    previousActiveElement.focus();
                }

                resolve(result);
            }

            function handleEscape(event) {
                if (event.key === "Escape") {
                    close(false);
                }
            }

            cancelButton.addEventListener("click", () => close(false));
            confirmButton.addEventListener("click", () => close(true));

            overlay.addEventListener("click", (event) => {
                if (event.target === overlay) {
                    close(false);
                }
            });

            document.addEventListener("keydown", handleEscape);
            cancelButton.focus();
        });
    }

    // Make functions available to other JavaScript files.
    window.showToast = showToast;
    window.showConfirm = showConfirm;

})();
