
// Shared session protection for contractor-only pages.
(function () {
    function guardContractorSession() {
        const token = sessionStorage.getItem("access_token");
        const role = sessionStorage.getItem("user_role");

        if (token && role === "contractor") return;

        // A signed-in admin landed on a contractor page: send them
        // to their own dashboard instead of destroying their session.
        if (token && role === "admin") {
            window.location.replace("index.html");
            return;
        }

        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");
        sessionStorage.removeItem("registration_status_token");
        window.location.replace("login.html");
    }

    guardContractorSession();

    // Re-check when restored from the back/forward cache after logout.
    window.addEventListener("pageshow", event => {
        if (event.persisted) guardContractorSession();
    });
})();

const CONTRACTOR_API_BASE_URL = window.API_BASE_URL;

function contractorLogout() {
    sessionStorage.removeItem("access_token");
    sessionStorage.removeItem("user_role");
    sessionStorage.removeItem("registration_status_token");
    window.location.replace("login.html");
}


function getContractorAuthHeaders() {
    const token = sessionStorage.getItem("access_token");
    const role = sessionStorage.getItem("user_role");

    if (!token || role !== "contractor") {
        contractorLogout();
        return null;
    }

    return {
        Authorization: `Bearer ${token}`
    };
}


function escapeContractorHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}


function formatContractorDate(value) {
    if (!value || typeof value !== "string") return "—";

    const date = new Date(`${value}T00:00:00`);

    if (Number.isNaN(date.getTime())) return "—";

    return date.toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric"
    });
}


function getContractorDocumentStatus(expiryDate) {
    if (!expiryDate) return "No Expiry";

    if (typeof expiryDate !== "string") return "Unknown";

    const expiry = new Date(`${expiryDate}T00:00:00`);

    if (Number.isNaN(expiry.getTime())) return "Unknown";

    const today = new Date();
    today.setHours(0, 0, 0, 0);

    const days = Math.floor(
        (expiry.getTime() - today.getTime()) / 86400000
    );

    if (days < 0) return "Expired";
    if (days <= 30) return "Expiring Soon";

    return "Valid";
}


async function contractorApiRequest(path, options = {}) {
    const authHeaders = getContractorAuthHeaders();

    if (!authHeaders) {
        throw new Error("Your session has ended. Please log in again.");
    }

    let response;

    try {
        const headers = {
            ...authHeaders,
            ...(options.headers || {})
        };

        response = await fetch(
            `${CONTRACTOR_API_BASE_URL}${path}`,
            {
                ...options,
                headers
            }
        );

    } catch (error) {
        console.error("Contractor API network error:", error);
        throw new Error("Unable to connect to the server. Please try again.");
    }

    if (response.status === 401 || response.status === 403) {
        contractorLogout();
        throw new Error("Your session has expired. Please log in again.");
    }

    let data = null;

    const contentType = response.headers.get("content-type") || "";

    if (contentType.includes("application/json")) {
        try {
            data = await response.json();
        } catch {
            throw new Error("Invalid response received from the server.");
        }
    }

    if (!response.ok) {
        const detail =
            typeof data?.detail === "string"
                ? data.detail
                : `Request failed (${response.status}).`;

        throw new Error(detail);
    }

    return {
        response,
        data
    };
}


// Initialize contractor logout button
document.addEventListener("DOMContentLoaded", () => {
    document
        .getElementById("contractor-logout-btn")
        ?.addEventListener("click", contractorLogout);
});
