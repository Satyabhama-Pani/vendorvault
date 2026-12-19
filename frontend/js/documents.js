
(function () {
    "use strict";

    const API_BASE_URL = window.API_BASE_URL;

    // =========================================
    // DOM ELEMENTS
    // =========================================

    const tableBody = document.getElementById("documents-table-body");
    const documentCount = document.getElementById("document-count");
    const searchInput = document.getElementById("document-search");

    const uploadDocumentBtn = document.getElementById("upload-document-btn");
    const documentModal = document.getElementById("document-modal");
    const closeDocumentModalBtn = document.getElementById("close-document-modal");
    const cancelDocumentUploadBtn = document.getElementById("cancel-document-upload");
    const documentForm = document.getElementById("document-form");
    const contractorSelect = document.getElementById("document-contractor");

    const submitBtn = document.getElementById("save-document-btn");
    const documentNameInput = document.getElementById("document-name");
    const fileInput = document.getElementById("document-file");
    const expiryInput = document.getElementById("document-expiry");

    const totalDocuments = document.getElementById("total-documents");
    const validDocuments = document.getElementById("valid-documents");
    const expiringDocuments = document.getElementById("expiring-documents");
    const expiredDocuments = document.getElementById("expired-documents");

    let documents = [];
    let isUploading = false;

    // =========================================
    // NOTIFICATIONS
    // =========================================

    function notify(message, type = "success") {
        if (typeof window.showToast === "function") {
            window.showToast(message, type);
        } else {
            alert(message);
        }
    }

    async function confirmAction(message) {
        if (typeof window.showConfirm === "function") {
            return await window.showConfirm(message);
        }

        return window.confirm(message);
    }

    // =========================================
    // AUTHENTICATION
    // =========================================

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

    async function handleUnauthorized(response) {
        if (response.status === 401 || response.status === 403) {
            sessionStorage.removeItem("access_token");
            sessionStorage.removeItem("user_role");
            sessionStorage.removeItem("registration_status_token");
            window.location.replace("login.html");
            return true;
        }

        return false;
    }

    // =========================================
    // API RESPONSE
    // =========================================

    async function readResponse(response) {
        const text = await response.text();

        if (!text) return {};

        try {
            return JSON.parse(text);
        } catch {
            return {};
        }
    }

    // =========================================
    // HTML ESCAPING
    // =========================================

    function escapeHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, char => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[char]);
    }

    // =========================================
    // DATE HELPERS
    // =========================================

    function formatDate(date) {
        if (!date) return "—";

        if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) {
            return "Invalid date";
        }

        const parsedDate = new Date(`${date}T00:00:00`);

        if (Number.isNaN(parsedDate.getTime())) {
            return "Invalid date";
        }

        return parsedDate.toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric"
        });
    }

    function getDocumentStatus(expiryDate) {
        if (!expiryDate) return "No Expiry";

        if (!/^\d{4}-\d{2}-\d{2}$/.test(expiryDate)) {
            return "Invalid Date";
        }

        const today = new Date();
        today.setHours(0, 0, 0, 0);

        const expiry = new Date(`${expiryDate}T00:00:00`);

        if (Number.isNaN(expiry.getTime())) {
            return "Invalid Date";
        }

        const difference = Math.floor(
            (expiry.getTime() - today.getTime()) / 86400000
        );

        if (difference < 0) return "Expired";
        if (difference <= 30) return "Expiring Soon";

        return "Valid";
    }

    // =========================================
    // DOCUMENT STATISTICS
    // =========================================

    function updateDocumentStats() {
        let valid = 0;
        let expiring = 0;
        let expired = 0;

        documents.forEach(doc => {
            const status = getDocumentStatus(doc.expiry_date);

            if (status === "Valid") valid++;
            else if (status === "Expiring Soon") expiring++;
            else if (status === "Expired") expired++;
        });

        totalDocuments.textContent = documents.length;
        validDocuments.textContent = valid;
        expiringDocuments.textContent = expiring;
        expiredDocuments.textContent = expired;
    }

    // =========================================
    // DISPLAY DOCUMENTS
    // =========================================

    function displayDocuments(data) {
        documentCount.textContent =
            `${data.length} document${data.length !== 1 ? "s" : ""}`;

        if (data.length === 0) {
            tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="table-message">
                        No documents found.
                    </td>
                </tr>
            `;
            return;
        }

        tableBody.innerHTML = data.map(doc => {
            const status = getDocumentStatus(doc.expiry_date);

            return `
                <tr>
                    <td>#${escapeHTML(doc.id)}</td>

                    <td>
                        <strong>${escapeHTML(doc.document_name)}</strong>
                    </td>

                    <td>${escapeHTML(doc.contractor_name)}</td>

                    <td>${formatDate(doc.upload_date)}</td>

                    <td>${formatDate(doc.expiry_date)}</td>

                    <td>
                        <span class="status-badge">
                            ${escapeHTML(status)}
                        </span>
                    </td>

                    <td>
                        <button
                            type="button"
                            class="action-btn download-btn"
                            data-id="${escapeHTML(doc.id)}">
                            Download
                        </button>

                        <button
                            type="button"
                            class="action-btn delete-btn"
                            data-id="${escapeHTML(doc.id)}">
                            Delete
                        </button>
                    </td>
                </tr>
            `;
        }).join("");
    }

    // =========================================
    // LOAD DOCUMENTS
    // =========================================

    async function loadDocuments() {
        const headers = getAuthHeaders();
        if (!headers) return;

        tableBody.innerHTML = `
            <tr>
                <td colspan="7" class="table-message">
                    Loading documents...
                </td>
            </tr>
        `;

        try {
            const response = await fetch(`${API_BASE_URL}/documents`, {
                method: "GET",
                headers
            });

            if (await handleUnauthorized(response)) return;

            const result = await readResponse(response);

            if (!response.ok) {
                throw new Error(
                    window.detailText(result.detail, "Failed to load documents.")
                );
            }

            if (!Array.isArray(result)) {
                throw new Error("Invalid document data received.");
            }

            documents = result;

            updateDocumentStats();
            displayDocuments(documents);

        } catch (error) {
            console.error("Documents loading error:", error);

            tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="table-message">
                        ${escapeHTML(error.message)}
                    </td>
                </tr>
            `;
        }
    }

    // =========================================
    // DOWNLOAD DOCUMENT
    // =========================================

    async function downloadDocument(documentId, button) {
        const headers = getAuthHeaders();
        if (!headers) return;

        button.disabled = true;

        try {
            const response = await fetch(
                `${API_BASE_URL}/documents/${documentId}/download`,
                {
                    method: "GET",
                    headers
                }
            );

            if (await handleUnauthorized(response)) return;

            if (!response.ok) {
                const result = await readResponse(response);

                throw new Error(
                    window.detailText(result.detail, "Could not download document.")
                );
            }

            const blob = await response.blob();

            if (blob.size === 0) {
                throw new Error("Downloaded file is empty.");
            }

            const downloadUrl = URL.createObjectURL(blob);
            const link = document.createElement("a");

            link.href = downloadUrl;
            link.download = `document-${documentId}.pdf`;

            document.body.appendChild(link);
            link.click();
            link.remove();

            // Allow browser time to process the download.
            setTimeout(() => {
                URL.revokeObjectURL(downloadUrl);
            }, 1000);

        } catch (error) {
            console.error("Download error:", error);
            notify(error.message, "error");

        } finally {
            button.disabled = false;
        }
    }

    // =========================================
    // DELETE DOCUMENT
    // =========================================

    async function deleteDocument(documentId, button) {
        const name = button.closest("tr")
            ?.querySelector("strong")?.textContent?.trim();
        const confirmed = await confirmAction(
            `Delete ${name ? `"${name}"` : "this document"}? ` +
            "This action cannot be undone."
        );

        if (!confirmed) return;

        const headers = getAuthHeaders();
        if (!headers) return;

        button.disabled = true;

        try {
            const response = await fetch(
                `${API_BASE_URL}/documents/${documentId}`,
                {
                    method: "DELETE",
                    headers
                }
            );

            if (await handleUnauthorized(response)) return;

            const result = await readResponse(response);

            if (!response.ok) {
                throw new Error(
                    window.detailText(result.detail, "Could not delete document.")
                );
            }

            notify("Document deleted successfully!");

            await loadDocuments();

        } catch (error) {
            console.error("Delete error:", error);
            notify(error.message, "error");

        } finally {
            button.disabled = false;
        }
    }

    // =========================================
    // TABLE EVENTS
    // =========================================

    tableBody.addEventListener("click", async function (event) {
        const target = event.target;

        if (!(target instanceof Element)) return;

        const downloadButton = target.closest(".download-btn");
        const deleteButton = target.closest(".delete-btn");

        if (!downloadButton && !deleteButton) return;

        const button = downloadButton || deleteButton;
        const documentId = Number(button.dataset.id);

        if (!Number.isSafeInteger(documentId) || documentId <= 0) {
            notify("Invalid document ID.", "error");
            return;
        }

        if (downloadButton) {
            await downloadDocument(documentId, downloadButton);
            return;
        }

        await deleteDocument(documentId, deleteButton);
    });

    // =========================================
    // LOAD CONTRACTORS DROPDOWN
    // =========================================

    let contractorsDropdownCache = null;

    async function loadContractorsDropdown() {
        if (contractorsDropdownCache) {
            contractorSelect.innerHTML = contractorsDropdownCache;
            return;
        }

        contractorSelect.innerHTML = `
            <option value="">Loading contractors...</option>
        `;

        const headers = getAuthHeaders();
        if (!headers) return;

        try {
            const response = await fetch(`${API_BASE_URL}/contractors`, {
                method: "GET",
                headers
            });

            if (await handleUnauthorized(response)) return;

            const contractors = await readResponse(response);

            if (!response.ok) {
                throw new Error(
                    window.detailText(contractors.detail, "Failed to load contractors.")
                );
            }

            if (!Array.isArray(contractors)) {
                throw new Error("Invalid contractor data received.");
            }

            if (contractors.length === 0) {
                contractorSelect.innerHTML = `
                    <option value="">No contractors available</option>
                `;
                return;
            }

            contractorsDropdownCache = `
                <option value="">Select a contractor</option>

                ${contractors.map(contractor => `
                    <option value="${escapeHTML(contractor.id)}">
                        ${escapeHTML(contractor.name)}
                        ${contractor.company_name
                            ? ` - ${escapeHTML(contractor.company_name)}`
                            : ""}
                    </option>
                `).join("")}
            `;
            contractorSelect.innerHTML = contractorsDropdownCache;

        } catch (error) {
            console.error("Contractor dropdown error:", error);

            contractorSelect.innerHTML = `
                <option value="">Unable to load contractors</option>
            `;

            notify(error.message, "error");
        }
    }

    // =========================================
    // SEARCH DOCUMENTS
    // =========================================

    let searchDebounce;
    searchInput.addEventListener("input", function () {
        window.clearTimeout(searchDebounce);
        const input = this;
        searchDebounce = window.setTimeout(() => runSearch(input), 120);
    });

    function runSearch(input) {
        const query = input.value.trim().toLowerCase();

        const filteredDocuments = documents.filter(doc => (
            String(doc.document_name || "").toLowerCase().includes(query) ||
            String(doc.contractor_name || "").toLowerCase().includes(query) ||
            String(doc.company_name || "").toLowerCase().includes(query) ||
            String(doc.id || "").includes(query)
        ));

        displayDocuments(filteredDocuments);
    }

    // =========================================
    // MODAL CONTROLS
    // =========================================

    function openDocumentModal() {
        documentForm.reset();

        documentModal.classList.add("active");
        documentModal.setAttribute("aria-hidden", "false");

        document.body.style.overflow = "hidden";

        loadContractorsDropdown();
        documentModal.querySelector("input, select")?.focus();
    }

    function closeDocumentModal() {
        if (isUploading) return;

        documentModal.classList.remove("active");
        documentModal.setAttribute("aria-hidden", "true");

        document.body.style.overflow = "";
        documentForm.reset();
    }

    uploadDocumentBtn.addEventListener("click", openDocumentModal);

    closeDocumentModalBtn.addEventListener("click", closeDocumentModal);
    cancelDocumentUploadBtn.addEventListener("click", closeDocumentModal);

    documentModal.addEventListener("click", function (event) {
        if (event.target === documentModal) {
            closeDocumentModal();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (
            event.key === "Escape" &&
            documentModal.classList.contains("active")
        ) {
            closeDocumentModal();
        }
    });

    // =========================================
    // UPLOAD DOCUMENT
    // =========================================

    documentForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        if (isUploading) return;

        const contractorId = Number(contractorSelect.value);
        const documentName = documentNameInput.value.trim();
        const file = fileInput.files[0];
        const expiryDate = expiryInput.value;

        if (
            !Number.isSafeInteger(contractorId) ||
            contractorId <= 0 ||
            !documentName ||
            !file
        ) {
            notify("Please fill all required fields.", "error");
            return;
        }

        if (documentName.length > 150) {
            notify("Document name is too long.", "error");
            return;
        }

        if (file.size === 0) {
            notify("Selected file is empty.", "error");
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            notify("File size cannot exceed 10 MB.", "error");
            return;
        }

        if (
            (file.type && file.type !== "application/pdf") ||
            !file.name.toLowerCase().endsWith(".pdf")
        ) {
            notify("Only PDF files are allowed.", "error");
            return;
        }

        const headers = getAuthHeaders();
        if (!headers) return;

        const formData = new FormData();

        formData.append("document_name", documentName);
        formData.append("file", file);

        if (expiryDate) {
            formData.append("expiry_date", expiryDate);
        }

        isUploading = true;
        submitBtn.disabled = true;
        submitBtn.textContent = "Uploading...";

        try {
            const response = await fetch(
                `${API_BASE_URL}/contractors/${contractorId}/documents`,
                {
                    method: "POST",
                    headers,
                    body: formData
                }
            );

            if (await handleUnauthorized(response)) return;

            const result = await readResponse(response);

            if (!response.ok) {
                const errorMessage = Array.isArray(result.detail)
                    ? result.detail.map(error => error.msg).join("\n")
                    : window.detailText(result.detail, "Document upload failed.");

                throw new Error(errorMessage);
            }

            notify("Document uploaded successfully!");

            closeDocumentModalAfterSuccess();

            await loadDocuments();

        } catch (error) {
            console.error("Document upload error:", error);
            notify(error.message || "Unable to connect to the server.", "error");

        } finally {
            isUploading = false;
            submitBtn.disabled = false;
            submitBtn.textContent = "Upload Document";
        }
    });

    function closeDocumentModalAfterSuccess() {
        documentModal.classList.remove("active");
        documentModal.setAttribute("aria-hidden", "true");

        document.body.style.overflow = "";
        documentForm.reset();
    }

    // =========================================
    // INITIALIZATION
    // =========================================

    async function initialize() {
        const headers = getAuthHeaders();
        if (!headers) return;

        await loadDocuments();

        const searchText = new URLSearchParams(window.location.search).get("search");
        if (searchText) {
            searchInput.value = searchText;
            runSearch(searchInput);
        }
    }

    initialize();

})();
