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
        statusDetail.textContent =
            "This registration status session is unavailable. Please return to login and sign in after approval.";
        return;
    }

    async function checkApprovalStatus() {
        if (checking) return;
        checking = true;

        try {
            const response = await fetch(
                `${API_BASE_URL}/registration-status?token=${encodeURIComponent(statusToken)}`,
                { method: "GET", cache: "no-store" }
            );

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Unable to check approval status.");
            }

            if (data.status === "approved") {
                if (!data.access_token || data.role !== "contractor") {
                    throw new Error("Invalid approval response.");
                }

                sessionStorage.setItem("access_token", data.access_token);
                sessionStorage.setItem("user_role", "contractor");
                sessionStorage.removeItem("registration_status_token");

                statusLabel.textContent = "Approved";
                statusIcon.textContent = "✓";
                statusMessage.textContent = "Your account has been approved.";
                statusDetail.textContent = "Redirecting to your Contractor Dashboard...";
                window.location.replace("contractor-dashboard.html");
                return;
            }

            if (data.status === "rejected") {
                statusLabel.textContent = "Not Approved";
                statusMessage.textContent = "Your registration was not approved.";
                statusDetail.textContent = "Please contact the administrator for more information.";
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
    window.setInterval(checkApprovalStatus, 5000);
})();
