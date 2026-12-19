(function () {
    "use strict";

    const API_BASE_URL = window.API_BASE_URL;
    const statusToken = sessionStorage.getItem("registration_status_token");
    const statusMessage = document.getElementById("approval-status-message");
    const statusDetail = document.getElementById("approval-status-detail");
    const statusLabel = document.querySelector(".status-label");
    const statusIcon = document.querySelector(".status-icon");
    const heading = document.getElementById("pending-heading");
    const signInLink = document.getElementById("pending-sign-in-link");
    const steps = document.querySelectorAll(".status-steps li");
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
                // signs in with their password (safer). Show the
                // approved state clearly and let the user click
                // through, instead of redirecting after 1.5 seconds
                // before they can read it.
                window.clearInterval(pollTimer);
                sessionStorage.removeItem("registration_status_token");

                if (heading) heading.textContent = "Account approved";
                if (statusLabel) {
                    statusLabel.textContent = "Approved";
                    statusLabel.classList.add("approved");
                }
                if (statusIcon) {
                    statusIcon.textContent = "✓";
                    statusIcon.classList.add("approved");
                }
                if (statusMessage) statusMessage.textContent =
                    "The admin has approved your account.";
                if (statusDetail) statusDetail.textContent =
                    "You can now sign in with the email and password " +
                    "you registered with. Your dashboard will open " +
                    "after sign in.";
                // Steps: submitted and approved are done, using the
                // dashboard is the current step.
                if (steps.length === 3) {
                    steps[0].className = "done";
                    steps[1].className = "done";
                    steps[2].className = "current";
                }
                if (signInLink) {
                    signInLink.textContent = "Sign in to your dashboard";
                    signInLink.focus();
                }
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
