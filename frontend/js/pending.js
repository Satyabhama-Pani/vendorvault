(function () {
    "use strict";

    const API_BASE_URL = window.API_BASE_URL;
    const statusToken = sessionStorage.getItem("registration_status_token");
    const statusMessage = document.getElementById("approval-status-message");
    const statusDetail = document.getElementById("approval-status-detail");
    const statusLabel = document.querySelector(".status-label");
    const statusIcon = document.querySelector(".status-icon");
    let checking = false;

    if (!statusToken) {
        if (statusDetail) statusDetail.textContent =
            "This registration status session is unavailable. Please return to login and sign in after approval.";
        return;
    }

    async function checkApprovalStatus() {
        if (checking) return;
        checking = true;

        try {
            // Token goes in a header, not the URL, so it does not end
            // up in server/proxy access logs.
            const response = await fetch(
                `${API_BASE_URL}/registration-status`,
                {
                    method: "GET",
                    cache: "no-store",
                    headers: { "X-Registration-Status-Token": statusToken }
                }
            );

            if (response.status === 401 || response.status === 404) {
                // Token invalid/expired: polling will never succeed.
                window.clearInterval(pollTimer);
                sessionStorage.removeItem("registration_status_token");
                if (statusDetail) statusDetail.textContent =
                    "This registration status session is unavailable. " +
                    "Please return to sign in after approval.";
                return;
            }

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Unable to check approval status.");
            }

            if (data.status === "approved") {
                // The status token never mints a session; the user
                // signs in with their password (safer).
                window.clearInterval(pollTimer);
                sessionStorage.removeItem("registration_status_token");

                if (statusLabel) statusLabel.textContent = "Approved";
                if (statusIcon) statusIcon.textContent = "✓";
                if (statusMessage) statusMessage.textContent = "Your account has been approved.";
                if (statusDetail) statusDetail.textContent =
                    "Redirecting to sign in — use the email and password you registered with.";
                window.setTimeout(function () {
                    window.location.replace("login.html");
                }, 1500);
                return;
            }

            if (data.status === "rejected") {
                // Terminal state: stop polling and drop the token.
                window.clearInterval(pollTimer);
                sessionStorage.removeItem("registration_status_token");
                if (statusLabel) statusLabel.textContent = "Not Approved";
                if (statusMessage) statusMessage.textContent = "Your registration was not approved.";
                if (statusDetail) statusDetail.textContent = "Please contact the administrator for more information.";
                return;
            }

            statusDetail.textContent =
                "Your account is still awaiting approval. This page will check again automatically.";
        } catch (error) {
            console.error("Approval status check failed:", error);
            statusDetail.textContent =
                "Could not check approval status. Retrying automatically...";
        } finally {
            checking = false;
        }
    }

    checkApprovalStatus();
    const pollTimer = window.setInterval(checkApprovalStatus, 5000);
})();
