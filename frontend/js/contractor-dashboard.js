
(function () {
    "use strict";

    const recentContainer = document.getElementById("contractor-recent-documents");

    const elements = {
        headerName: document.getElementById("contractor-header-name"),
        avatar: document.getElementById("contractor-avatar"),
        welcomeTitle: document.getElementById("contractor-welcome-title"),
        total: document.getElementById("contractor-total-documents"),
        valid: document.getElementById("contractor-valid-documents"),
        expiring: document.getElementById("contractor-expiring-documents"),
        expired: document.getElementById("contractor-expired-documents")
    };

    function setText(element, value) {
        if (element) {
            element.textContent = String(value ?? "—");
        }
    }

    function showError(message) {
        if (typeof window.showToast === "function") {
            window.showToast(message, "error");
        }
    }

    function showRecentError(message) {
        if (recentContainer) {
            recentContainer.innerHTML = `
                <div class="contractor-inline-error">
                    ${escapeContractorHTML(message)}
                </div>
            `;
        }
    }

    function isValidObject(value) {
        return value !== null &&
            typeof value === "object" &&
            !Array.isArray(value);
    }

    function updateProfile(profile) {
        if (!isValidObject(profile)) {
            throw new Error("Invalid profile data received.");
        }

        const name = String(profile.name || "Contractor").trim() || "Contractor";

        setText(elements.headerName, name);
        setText(elements.avatar, name.charAt(0).toUpperCase());
        setText(elements.welcomeTitle, `Welcome, ${name}`);
    }

    function updateStats(stats) {
        if (!isValidObject(stats)) {
            throw new Error("Invalid dashboard statistics received.");
        }

        const fields = [
            ["total", "total_documents"],
            ["valid", "valid_documents"],
            ["expiring", "expiring_soon"],
            ["expired", "expired_documents"]
        ];

        fields.forEach(([elementKey, dataKey]) => {
            const value = Number(stats[dataKey] ?? 0);

            if (!Number.isSafeInteger(value) || value < 0) {
                throw new Error("Invalid dashboard statistics received.");
            }

            setText(elements[elementKey], value);
        });
    }

    function getSafeStatusClass(status) {
        const classes = {
            "Valid": "valid",
            "Expiring Soon": "expiring-soon",
            "Expired": "expired",
            "No Expiry": "no-expiry",
            "Invalid Date": "invalid-date"
        };

        return classes[status] || "unknown";
    }

    function displayRecentDocuments(recent) {
        if (!recentContainer) return;

        if (!Array.isArray(recent)) {
            throw new Error("Invalid recent documents data received.");
        }

        if (recent.length === 0) {
            recentContainer.innerHTML = `
                <div class="contractor-empty-state">
                    <h3>No documents uploaded yet</h3>
                    <p>Your recent uploads will appear here.</p>
                    <a href="contractor-documents.html" class="contractor-text-link">
                        Upload your first document
                    </a>
                </div>
            `;
            return;
        }

        recentContainer.innerHTML = recent.map(doc => {
            if (!isValidObject(doc)) {
                return "";
            }

            const status = getContractorDocumentStatus(doc.expiry_date);
            const statusClass = getSafeStatusClass(status);

            return `
                <a class="contractor-recent-item recent-link" href="contractor-documents.html?search=${encodeURIComponent(doc.document_name || "")}">
                    <div class="contractor-file-icon">
                        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>
                            <path d="M14 2v6h6"/>
                        </svg>
                    </div>

                    <div class="contractor-recent-details">
                        <strong>${escapeContractorHTML(doc.document_name || "Untitled document")}</strong>
                        <span>Uploaded ${escapeContractorHTML(formatContractorDate(doc.upload_date))}</span>
                    </div>

                    <span class="contractor-status ${statusClass}">
                        ${escapeContractorHTML(status)}
                    </span>
                </a>
            `;
        }).join("");
    }

    async function loadContractorDashboard() {
        if (recentContainer) {
            recentContainer.textContent = "Loading documents...";
        }

        try {
            const results = await Promise.allSettled([
                contractorApiRequest("/contractor/me"),
                contractorApiRequest("/contractor/dashboard/stats"),
                contractorApiRequest("/contractor/dashboard/recent-documents")
            ]);

            const errors = [];

            // Profile
            if (results[0].status === "fulfilled") {
                try {
                    updateProfile(results[0].value.data);
                } catch (error) {
                    errors.push(error.message);
                }
            } else {
                errors.push("Unable to load contractor profile.");
            }

            // Statistics
            if (results[1].status === "fulfilled") {
                try {
                    updateStats(results[1].value.data);
                } catch (error) {
                    errors.push(error.message);
                }
            } else {
                errors.push("Unable to load dashboard statistics.");
            }

            // Recent documents
            if (results[2].status === "fulfilled") {
                try {
                    displayRecentDocuments(results[2].value.data);
                } catch (error) {
                    showRecentError(error.message || "Unable to load recent documents.");
                    errors.push("Unable to display recent documents.");
                }
            } else {
                showRecentError("Unable to load recent documents.");
                errors.push("Unable to load recent documents.");
            }

            if (errors.length > 0) {
                showError(errors.join(" "));
                console.error("Contractor dashboard errors:", errors);
            }

        } catch (error) {
            console.error("Contractor dashboard error:", error);
            showRecentError("Unable to load dashboard data.");
            showError(error.message || "Unable to load dashboard.");
        }
    }

    document.addEventListener("DOMContentLoaded", loadContractorDashboard);

})();
