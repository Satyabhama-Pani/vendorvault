
const API_BASE_URL = "http://127.0.0.1:8000";

// Load dashboard statistics
async function loadDashboardStats() {
    try {
        const response = await fetch(`${API_BASE_URL}/dashboard/stats`);

        if (!response.ok) {
            throw new Error("Failed to fetch dashboard statistics");
        }

        const data = await response.json();

        document.getElementById("total-contractors").textContent =
            data.total_contractors;

        document.getElementById("total-documents").textContent =
            data.total_documents;

        document.getElementById("expiring-documents").textContent =
            data.expiring_soon;

        document.getElementById("valid-documents").textContent =
            data.valid_documents;

    } catch (error) {
        console.error("Dashboard statistics error:", error);
    }
}


// Safely display API text
function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, character => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[character]);
}


// Load recent contractors

async function loadRecentContractors() {
    const container = document.getElementById("recent-contractors");

    try {
        const response = await fetch(
            `${API_BASE_URL}/dashboard/recent-contractors`
        );

        if (!response.ok) {
            throw new Error("Failed to fetch recent contractors");
        }

        const contractors = await response.json();

        if (contractors.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <h4>No contractors found</h4>
                    <p>Add your first contractor to get started.</p>
                </div>
            `;
            return;
        }

        // Remove empty-state styling when contractors exist
        container.classList.remove("empty-state");

        container.innerHTML = contractors.map(contractor => `
            <div class="contractor-item">
                <div class="contractor-avatar">
                    ${escapeHTML(contractor.name.charAt(0).toUpperCase())}
                </div>

                <div class="contractor-details">
                    <h4>${escapeHTML(contractor.name)}</h4>
                    <p>${escapeHTML(contractor.company_name || "No company")}</p>
                </div>

                <span class="contractor-service">
                    ${escapeHTML(contractor.service_type)}
                </span>
            </div>
        `).join("");

    } catch (error) {
        console.error("Recent contractors error:", error);
        container.innerHTML = "<p>Unable to load contractors.</p>";
    }
}


// Load recent documents

async function loadRecentDocuments() {
    const container = document.getElementById("recent-documents");

    try {
        const response = await fetch(
            `${API_BASE_URL}/dashboard/recent-documents`
        );

        if (!response.ok) {
            throw new Error("Failed to fetch recent documents");
        }

        const documents = await response.json();

        if (documents.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <h4>No documents uploaded yet</h4>
                    <p>Recently uploaded documents will appear here.</p>
                </div>
            `;
            return;
        }

        // Remove empty-state styling when documents exist
        container.classList.remove("empty-state");

        container.innerHTML = documents.map(document => `
            <div class="document-item">
                <div class="document-avatar">
                    <span>PDF</span>
                </div>

                <div class="document-details">
                    <h4>${escapeHTML(document.document_name)}</h4>
                    <p>${escapeHTML(document.contractor_name)}</p>
                    <span>Uploaded: ${escapeHTML(document.upload_date)}</span>
                </div>
            </div>
        `).join("");

    } catch (error) {
        console.error("Recent documents error:", error);
        container.innerHTML = "<p>Unable to load documents.</p>";
    }
}


// Initialize dashboard
document.addEventListener("DOMContentLoaded", () => {
    loadDashboardStats();
    loadRecentContractors();
    loadRecentDocuments();
});
