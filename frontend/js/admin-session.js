
 /*
 * VendorVault Admin Session
 * Protects admin pages and handles sidebar logout.
 */
(function () {
    "use strict";

    const accessToken = sessionStorage.getItem("access_token");
    const userRole = sessionStorage.getItem("user_role");

    // Validate admin session
    if (!accessToken || userRole !== "admin") {
        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");

        window.location.replace("login.html");
        return;
    }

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

        window.location.replace("login.html");
    });
})();
