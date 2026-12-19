
 /*
 * VendorVault Admin Session
 * Protects admin pages and handles sidebar logout.
 */
(function () {
    "use strict";

    function guardAdminSession() {
        const accessToken = sessionStorage.getItem("access_token");
        const userRole = sessionStorage.getItem("user_role");

        if (accessToken && userRole === "admin") return true;

        // A signed-in contractor landed on an admin page: send them
        // to their own dashboard instead of destroying their session.
        if (accessToken && userRole === "contractor") {
            window.location.replace("contractor-dashboard.html");
            return false;
        }

        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");
        sessionStorage.removeItem("registration_status_token");
        window.location.replace("login.html");
        return false;
    }

    if (!guardAdminSession()) return;

    // Re-check when restored from the back/forward cache after logout.
    window.addEventListener("pageshow", event => {
        if (event.persisted) guardAdminSession();
    });

    // Shared logout handling
    document.addEventListener("click", function (event) {
        const target = event.target;

        if (!(target instanceof Element)) {
            return;
        }

        const logoutButton = target.closest("#logout-btn");

        if (!logoutButton) {
            return;
        }

        logoutButton.disabled = true;
        logoutButton.setAttribute("aria-busy", "true");

        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");
        sessionStorage.removeItem("registration_status_token");

        window.location.replace("login.html");
    });
})();
