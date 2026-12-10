function showToast(message, type = "success") {

    let container = document.getElementById("toast-container");

    if (!container) {
        container = document.createElement("div");
        container.id = "toast-container";
        document.body.appendChild(container);
    }

    const toast = document.createElement("div");

    toast.className = `toast toast-${type}`;
    toast.textContent = message;

    container.appendChild(toast);

    setTimeout(() => {
        toast.classList.add("toast-hide");

        setTimeout(() => {
            toast.remove();
        }, 300);

    }, 3000);
}

function showConfirm(message) {

    return new Promise((resolve) => {

        const overlay = document.createElement("div");
        overlay.className = "confirm-overlay";

        overlay.innerHTML = `
            <div class="confirm-modal">
                <h3>Confirm Deletion</h3>
                <p class="confirm-message"></p>

                <div class="confirm-actions">
                    <button class="confirm-cancel">Cancel</button>
                    <button class="confirm-delete">Delete</button>
                </div>
            </div>
        `;

        overlay.querySelector(".confirm-message").textContent = message;

        document.body.appendChild(overlay);
        document.body.style.overflow = "hidden";

        const close = (result) => {
            overlay.remove();
            document.body.style.overflow = "";
            resolve(result);
        };

        overlay.querySelector(".confirm-cancel")
            .addEventListener("click", () => close(false));

        overlay.querySelector(".confirm-delete")
            .addEventListener("click", () => close(true));

        overlay.addEventListener("click", (event) => {
            if (event.target === overlay) close(false);
        });

        document.addEventListener("keydown", function handleEscape(event) {
            if (event.key === "Escape" && document.body.contains(overlay)) {
                document.removeEventListener("keydown", handleEscape);
                close(false);
            }
        });
    });
}