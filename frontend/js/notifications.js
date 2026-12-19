
(function () {
    "use strict";

    const elements = {
        bell: document.getElementById("notification-bell"),
        count: document.getElementById("notification-count"),
        panel: document.getElementById("notification-panel"),
        list: document.getElementById("notification-list")
    };

    if (!elements.bell || !elements.count ||
        !elements.panel || !elements.list) {
        return;
    }

    let notifications = [];
    let loading = false;
    let hasLoaded = false;

    // Instant shell: show the last list from this tab session
    // immediately, then refresh in the background.
    try {
        const cached = JSON.parse(
            sessionStorage.getItem("vendorvault_notifications") || "[]"
        );
        if (Array.isArray(cached)) notifications = cached;
    } catch { notifications = []; }

    function escapeHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, character => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[character]);
    }

    function formatDate(value) {
        if (!value) return "Date unavailable";

        const date = new Date(value);

        if (Number.isNaN(date.getTime())) {
            return "Date unavailable";
        }

        return date.toLocaleString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric",
            hour: "2-digit",
            minute: "2-digit"
        });
    }

    async function apiRequest(path, options = {}) {
        const role = sessionStorage.getItem("user_role");

        // Contractor API
        if (role === "contractor") {
            return contractorApiRequest(path, options);
        }

        // Admin API
        if (role === "admin") {
            const headers = getAuthHeaders();

            if (!headers) {
                throw new Error("Admin session expired.");
            }

            let response;

            try {
                response = await fetch(
                    `${window.API_BASE_URL}${path}`,
                    {
                        ...options,
                        headers: {
                            ...headers,
                            ...(options.headers || {})
                        }
                    }
                );
            } catch {
                throw new Error("Unable to connect to the server.");
            }

            if (response.status === 401 || response.status === 403) {
                handleAdminSessionError(response.status);
                throw new Error("Session expired.");
            }

            let data = null;

            if (
                (response.headers.get("content-type") || "")
                    .includes("application/json")
            ) {
                data = await response.json();
            }

            if (!response.ok) {
                throw new Error(
                    window.detailText(data?.detail, "Notification request failed.")
                );
            }

            return { response, data };
        }

        throw new Error("Invalid user role.");
    }

    function updateUnreadCount() {
        const unread = notifications.filter(
            notification => !notification.is_read
        ).length;

        elements.count.textContent = unread > 99 ? "99+" : unread;
        elements.count.hidden = unread === 0;
        elements.bell.setAttribute(
            "aria-label",
            unread > 0 ? `Notifications, ${unread} unread` : "Notifications"
        );
    }

    function renderNotifications() {
        updateUnreadCount();

        if (notifications.length === 0) {
            elements.list.innerHTML = `
                <p>No notifications yet. Expiry reminders will appear here.</p>
            `;
            return;
        }

        elements.list.innerHTML = notifications.map(notification => {
            const id = Number(notification.id);

            if (!Number.isSafeInteger(id) || id <= 0) {
                return "";
            }

            const title = escapeHTML(notification.title);
            const message = escapeHTML(notification.message);
            const date = escapeHTML(
                formatDate(notification.created_at)
            );

            return `
                <div class="notification-item ${
                    notification.is_read ? "" : "unread"
                }">

                    <strong>${title}</strong>

                    <span>${message}</span>

                    <span>${date}</span>

                    ${
                        notification.is_read
                            ? ""
                            : `<button
                                type="button"
                                data-notification-id="${id}"
                                class="mark-notification-read">
                                Mark as read
                               </button>`
                    }

                </div>
            `;
        }).join("");
    }

    async function loadNotifications() {
        if (loading) return;
        loading = true;
        // Keep the current/cached list visible while refreshing;
        // skeleton only on the very first load with nothing to show.
        if (!hasLoaded && notifications.length === 0) {
            elements.list.innerHTML =
                '<div class="notification-skeleton" aria-label="Loading notifications">' +
                '<div class="notification-skeleton-line mid"></div>' +
                '<div class="notification-skeleton-line"></div>' +
                '<div class="notification-skeleton-line short"></div></div>';
        }

        try {
            const result = await apiRequest("/notifications");

            if (!Array.isArray(result.data)) {
                throw new Error("Invalid notification data received.");
            }

            notifications = result.data;
            hasLoaded = true;
            try {
                sessionStorage.setItem(
                    "vendorvault_notifications",
                    JSON.stringify(notifications.slice(0, 50))
                );
            } catch { /* cache is best-effort */ }
            renderNotifications();

        } catch (error) {
            console.error("Notification loading error:", error);

            elements.list.innerHTML = `
                <p>Could not load notifications. ${escapeHTML(error.message)}</p>
                <p><button type="button" class="retry-notifications">Try again</button></p>
            `;
        } finally {
            loading = false;
        }
    }

    async function markAsRead(notificationId) {
        const notification = notifications.find(
            item => Number(item.id) === notificationId
        );

        if (!notification || notification.is_read) return;

        try {
            await apiRequest(
                `/notifications/${notificationId}/read`,
                { method: "PATCH" }
            );

            notification.is_read = true;
            try {
                sessionStorage.setItem(
                    "vendorvault_notifications",
                    JSON.stringify(notifications.slice(0, 50))
                );
            } catch { /* best-effort */ }
            renderNotifications();

        } catch (error) {
            console.error("Mark as read error:", error);

            if (typeof window.showToast === "function") {
                window.showToast(error.message, "error");
            }
            renderNotifications();
        }
    }

    if (notifications.length > 0) renderNotifications();
    else updateUnreadCount();

    elements.bell.addEventListener("click", () => {
        const isOpen = !elements.panel.hidden;

        elements.panel.hidden = isOpen;
        elements.bell.setAttribute(
            "aria-expanded",
            String(!isOpen)
        );
        // Refresh on open so reminders generated elsewhere
        // (e.g. Generate Reminders) show without a page reload.
        if (!isOpen) loadNotifications();
    });

    elements.list.addEventListener("click", event => {
        if (event.target.closest(".retry-notifications")) {
            loadNotifications();
            return;
        }
        const button = event.target.closest(
            ".mark-notification-read"
        );

        if (!button) return;

        const notificationId = Number(
            button.dataset.notificationId
        );

        if (Number.isSafeInteger(notificationId)) {
            button.disabled = true;
            markAsRead(notificationId);
        }
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !elements.panel.hidden) {
            elements.panel.hidden = true;
            elements.bell.setAttribute("aria-expanded", "false");
            elements.bell.focus();
        }
    });

    document.addEventListener("click", event => {
        if (!event.target.closest(".notification-wrapper")) {
            elements.panel.hidden = true;
            elements.bell.setAttribute("aria-expanded", "false");
        }
    });

    loadNotifications();

})();
