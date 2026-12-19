
const APP_API_BASE_URL = window.API_BASE_URL;

// Admin session validation
function getAuthHeaders() {
    const token = sessionStorage.getItem("access_token");
    const role = sessionStorage.getItem("user_role");

    if (!token || role !== "admin") {
        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");
        sessionStorage.removeItem("registration_status_token");
        window.location.replace("login.html");
        return null;
    }

    return {
        Authorization: `Bearer ${token}`
    };
}


// Handle expired or invalid sessions
function handleAdminSessionError(status) {
    if (status === 401 || status === 403) {
        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");
        sessionStorage.removeItem("registration_status_token");
        window.location.replace("login.html");
        return true;
    }

    return false;
}


// Safely display API text
function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}


// Load dashboard statistics
async function loadDashboardStats() {
    try {
        const headers = getAuthHeaders();
        if (!headers) return;

        const response = await fetch(
            `${APP_API_BASE_URL}/dashboard/stats`,
            { headers }
        );

        if (handleAdminSessionError(response.status)) return;

        if (!response.ok) {
            throw new Error(
                `Failed to fetch dashboard statistics: ${response.status}`
            );
        }

        const data = await response.json();

        const elements = {
            "total-contractors": data.total_contractors,
            "total-documents": data.total_documents,
            "expiring-documents": data.expiring_soon,
            "valid-documents": data.valid_documents
        };

        Object.entries(elements).forEach(([id, value]) => {
            const element = document.getElementById(id);

            if (element) {
                element.textContent = value ?? 0;
            }
        });

        // Surface expiry risk first, using the same stats response
        // (expired_documents was already returned but never shown).
        const expired = Number(data.expired_documents) || 0;
        const expiring = Number(data.expiring_soon) || 0;
        const banner = document.getElementById("attention-banner");
        const bannerTitle = document.getElementById("attention-title");
        const bannerText = document.getElementById("attention-text");
        document.getElementById("expiring-card")
            ?.classList.toggle("has-risk", expiring > 0 || expired > 0);

        if (banner && bannerTitle && bannerText) {
            banner.hidden = false;
            if (expired > 0 || expiring > 0) {
                banner.classList.remove("is-clear");
                bannerTitle.textContent = "Documents need attention";
                bannerText.textContent =
                    `${expired} expired and ${expiring} expiring ` +
                    "within 30 days. Review them before they lapse.";
            } else {
                banner.classList.add("is-clear");
                bannerTitle.textContent = "All documents are in date";
                bannerText.textContent =
                    "Nothing is expired or expiring in the next 30 days.";
            }
        }

    } catch (error) {
        console.error("Dashboard statistics error:", error);
        const banner = document.getElementById("attention-banner");
        const bannerText = document.getElementById("attention-text");
        if (banner && bannerText) {
            banner.hidden = false;
            bannerText.textContent =
                "Could not load document status. Refresh to try again.";
        }
    }
}


// Load recent contractors
async function loadRecentContractors() {
    const container = document.getElementById("recent-contractors");

    if (!container) return;

    try {
        const headers = getAuthHeaders();
        if (!headers) return;

        const response = await fetch(
            `${APP_API_BASE_URL}/dashboard/recent-contractors`,
            { headers }
        );

        if (handleAdminSessionError(response.status)) return;

        if (!response.ok) {
            throw new Error(
                `Failed to fetch recent contractors: ${response.status}`
            );
        }

        const contractors = await response.json();

        if (!Array.isArray(contractors)) {
            throw new Error("Invalid contractors response.");
        }

        if (contractors.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <h4>No contractors found</h4>
                    <p>Add your first contractor to get started.</p>
                </div>
            `;
            return;
        }

        container.classList.remove("empty-state");

        container.innerHTML = contractors.map(contractor => `
            <a class="contractor-item recent-link" href="contractors.html?search=${encodeURIComponent(contractor.name || "")}">
                <div class="contractor-avatar">
                    ${escapeHTML(
                        String(contractor.name ?? "").charAt(0).toUpperCase() || "?"
                    )}
                </div>

                <div class="contractor-details">
                    <h4>${escapeHTML(contractor.name)}</h4>
                    <p>${escapeHTML(contractor.company_name || "No company")}</p>
                </div>

                <span class="contractor-service">
                    ${escapeHTML(contractor.service_type || "Not specified")}
                </span>
            </a>
        `).join("");

    } catch (error) {
        console.error("Recent contractors error:", error);
        container.textContent = "Unable to load contractors.";
    }
}


// Load recent documents
async function loadRecentDocuments() {
    const container = document.getElementById("recent-documents");

    if (!container) return;

    try {
        const headers = getAuthHeaders();
        if (!headers) return;

        const response = await fetch(
            `${APP_API_BASE_URL}/dashboard/recent-documents`,
            { headers }
        );

        if (handleAdminSessionError(response.status)) return;

        if (!response.ok) {
            throw new Error(
                `Failed to fetch recent documents: ${response.status}`
            );
        }

        const documents = await response.json();

        if (!Array.isArray(documents)) {
            throw new Error("Invalid documents response.");
        }

        if (documents.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <h4>No documents uploaded yet</h4>
                    <p>Recently uploaded documents will appear here.</p>
                </div>
            `;
            return;
        }

        container.classList.remove("empty-state");

        container.innerHTML = documents.map(document => `
            <a class="document-item recent-link" href="documents.html?search=${encodeURIComponent(document.document_name || "")}">
                <div class="document-avatar">
                    <span>PDF</span>
                </div>

                <div class="document-details">
                    <h4>${escapeHTML(document.document_name)}</h4>
                    <p>${escapeHTML(document.contractor_name)}</p>
                    <span>Uploaded: ${escapeHTML(document.upload_date)}</span>
                </div>
            </a>
        `).join("");

    } catch (error) {
        console.error("Recent documents error:", error);
        container.textContent = "Unable to load documents.";
    }
}


// Add-contractor shortcut (was an inline script in index.html)
document.getElementById("add-contractor-btn")
    ?.addEventListener("click", () => {
        window.location.href = "contractors.html?add=1";
    });

// Initialize dashboard
document.addEventListener("DOMContentLoaded", () => {
    if (!getAuthHeaders()) return;

    loadDashboardStats();
    loadRecentContractors();
    loadRecentDocuments();
});
