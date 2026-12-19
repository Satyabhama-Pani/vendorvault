
(function () {
    "use strict";

    const API_BASE_URL = window.API_BASE_URL;

    const documentsBody = document.getElementById("contractor-documents-body");
    const documentSearch = document.getElementById("contractor-document-search");
    const documentCount = document.getElementById("contractor-document-count");

    const uploadForm = document.getElementById("contractor-upload-form");
    const uploadFileInput = document.getElementById("upload-document-file");
    const uploadNameInput = document.getElementById("upload-document-name");
    const expiryInput = document.getElementById("upload-expiry-date");
    const submitButton = document.getElementById("upload-document-submit");
    const uploadMessage = document.getElementById("upload-form-message");
    const selectedFileName = document.getElementById("selected-file-name");

    let contractorDocuments = [];
    let currentContractorId = null;
    let isUploading = false;

    function notify(message, type = "success") {
        if (typeof window.showToast === "function") {
            window.showToast(message, type);
        }
    }

    function isValidObject(value) {
        return value !== null &&
            typeof value === "object" &&
            !Array.isArray(value);
    }

    function showUploadMessage(message, isError = false) {
        if (!uploadMessage) return;

        uploadMessage.textContent = message;
        uploadMessage.classList.toggle("error", isError);
    }

    function showTableError(message) {
        if (documentsBody) {
            documentsBody.innerHTML = `
                <tr>
                    <td colspan="5" class="contractor-table-message">
                        ${escapeContractorHTML(message)}
                    </td>
                </tr>
            `;
        }

        if (documentCount) {
            documentCount.textContent = "Could not load documents";
        }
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

    function renderContractorDocuments(items) {
        if (!documentsBody || !documentCount) return;

        documentCount.textContent =
            `${items.length} document${items.length === 1 ? "" : "s"}`;

        if (items.length === 0) {
            documentsBody.innerHTML = `
                <tr>
                    <td colspan="5" class="contractor-table-message">
                        No documents found.
                    </td>
                </tr>
            `;
            return;
        }

        documentsBody.innerHTML = items.map(doc => {
            if (!isValidObject(doc)) return "";

            const documentId = Number(doc.id);

            if (!Number.isSafeInteger(documentId) || documentId <= 0) {
                return "";
            }

            const status = getContractorDocumentStatus(doc.expiry_date);
            const statusClass = getSafeStatusClass(status);

            return `
                <tr>
                    <td>
                        <div class="contractor-document-name">
                            <span class="contractor-pdf-mark">PDF</span>
                            <strong>${escapeContractorHTML(doc.document_name || "Untitled document")}</strong>
                        </div>
                    </td>

                    <td>${escapeContractorHTML(formatContractorDate(doc.upload_date))}</td>

                    <td>${escapeContractorHTML(formatContractorDate(doc.expiry_date))}</td>

                    <td>
                        <span class="contractor-status ${statusClass}">
                            ${escapeContractorHTML(status)}
                        </span>
                    </td>

                    <td>
                        <button
                            type="button"
                            class="contractor-download-btn"
                            data-document-id="${documentId}">
                            Download
                        </button>
                    </td>
                </tr>
            `;
        }).join("");

        if (!documentsBody.innerHTML.trim()) {
            showTableError("No valid documents found.");
        }
    }

    function filterContractorDocuments() {
        if (!documentSearch) return;

        const query = documentSearch.value.trim().toLowerCase();

        const filtered = contractorDocuments.filter(doc =>
            String(doc.document_name || "").toLowerCase().includes(query)
        );

        renderContractorDocuments(filtered);
    }

    async function loadContractorDocuments(refreshDocumentsOnly = false) {
        if (documentsBody) {
            documentsBody.innerHTML = `
                <tr>
                    <td colspan="5" class="contractor-table-message">
                        Loading documents...
                    </td>
                </tr>
            `;
        }

        try {
            // Profile and documents fail independently: a profile
            // error must not hide documents, and vice versa.
            const [profileResult, documentsResult] =
                await Promise.allSettled([
                    refreshDocumentsOnly && currentContractorId
                        ? Promise.resolve(null)
                        : contractorApiRequest("/contractor/me"),
                    contractorApiRequest("/documents")
                ]);

            if (profileResult.status === "fulfilled" && profileResult.value) {
                const profile = profileResult.value.data;

                if (isValidObject(profile)) {
                    const contractorId = Number(profile.id);
                    if (Number.isSafeInteger(contractorId) && contractorId > 0) {
                        currentContractorId = contractorId;
                    }
                    const name = String(profile.name || "Contractor").trim() || "Contractor";
                    const headerName = document.getElementById("contractor-header-name");
                    const avatar = document.getElementById("contractor-avatar");
                    if (headerName) headerName.textContent = name;
                    if (avatar) avatar.textContent = name.charAt(0).toUpperCase();
                }
            } else if (profileResult.status === "rejected") {
                console.error("Contractor profile loading error:", profileResult.reason);
            }

            if (documentsResult.status === "rejected") {
                throw documentsResult.reason;
            }

            const documents = documentsResult.value.data;

            if (!Array.isArray(documents)) {
                throw new Error("Invalid documents data received.");
            }

            contractorDocuments = documents;
            filterContractorDocuments();

        } catch (error) {
            console.error("Contractor documents loading error:", error);

            contractorDocuments = [];

            showTableError(error.message || "Unable to load documents.");
            notify(error.message || "Unable to load documents.", "error");
        }
    }

    async function uploadContractorDocument(event) {
        event.preventDefault();

        if (isUploading) return;

        if (!currentContractorId) {
            notify("Your contractor profile could not be identified. Reload the page.", "error");
            return;
        }

        if (!uploadForm.reportValidity()) return;

        const name = uploadNameInput.value.trim();
        const file = uploadFileInput.files[0];
        const expiryDate = expiryInput.value;

        if (!name) {
            showUploadMessage("Document name is required.", true);
            return;
        }

        if (name.length > 150) {
            showUploadMessage("Document name cannot exceed 150 characters.", true);
            return;
        }

        if (!file) {
            showUploadMessage("Please select a PDF file.", true);
            return;
        }

        if (file.size === 0) {
            showUploadMessage("The selected file is empty.", true);
            return;
        }

        if (file.size > 10 * 1024 * 1024) {
            showUploadMessage("The selected file exceeds the 10 MB limit.", true);
            return;
        }

        const isPdfExtension = file.name.toLowerCase().endsWith(".pdf");
        const isPdfMime = !file.type || file.type === "application/pdf";

        if (!isPdfExtension || !isPdfMime) {
            showUploadMessage("Only PDF files are allowed.", true);
            return;
        }

        const formData = new FormData();
        formData.append("document_name", name);
        formData.append("file", file);

        if (expiryDate) {
            formData.append("expiry_date", expiryDate);
        }

        isUploading = true;
        submitButton.disabled = true;
        submitButton.textContent = "Uploading...";
        showUploadMessage("");

        try {
            await contractorApiRequest(
                `/contractors/${currentContractorId}/documents`,
                {
                    method: "POST",
                    body: formData
                }
            );

            uploadForm.reset();

            if (selectedFileName) {
                selectedFileName.textContent = "No file selected";
            }

            showUploadMessage("Document uploaded successfully.");
            notify("Document uploaded successfully.");

            await loadContractorDocuments(true);

        } catch (error) {
            console.error("Contractor document upload error:", error);

            showUploadMessage(
                error.message || "Document upload failed.",
                true
            );

            notify(error.message || "Document upload failed.", "error");

        } finally {
            isUploading = false;
            submitButton.disabled = false;
            submitButton.textContent = "Upload Document";
        }
    }

    async function downloadContractorDocument(button) {
        const documentId = Number(button.dataset.documentId);

        if (!Number.isSafeInteger(documentId) || documentId <= 0) {
            notify("Invalid document ID.", "error");
            return;
        }

        button.disabled = true;
        button.textContent = "Preparing...";

        try {
            const result = await contractorApiRequest(
                `/documents/${documentId}/download`
            );

            const response = result.response;

            if (!response || !response.ok) {
                throw new Error("Unable to download document.");
            }

            const blob = await response.blob();

            if (blob.size === 0) {
                throw new Error("Downloaded file is empty.");
            }

            const objectUrl = URL.createObjectURL(blob);
            const link = document.createElement("a");

            link.href = objectUrl;
            link.download = `document-${documentId}.pdf`;

            document.body.appendChild(link);
            link.click();
            link.remove();

            setTimeout(() => {
                URL.revokeObjectURL(objectUrl);
            }, 1000);

        } catch (error) {
            console.error("Contractor document download error:", error);
            notify(error.message || "Unable to download document.", "error");

        } finally {
            button.disabled = false;
            button.textContent = "Download";
        }
    }

    function initialize() {
        if (
            !documentsBody ||
            !documentSearch ||
            !documentCount ||
            !uploadForm ||
            !uploadFileInput ||
            !uploadNameInput ||
            !expiryInput ||
            !submitButton ||
            !uploadMessage ||
            !selectedFileName
        ) {
            console.error("Contractor documents: Required HTML elements are missing.");
            return;
        }

        let searchDebounce;
        documentSearch.addEventListener("input", () => {
            window.clearTimeout(searchDebounce);
            searchDebounce = window.setTimeout(filterContractorDocuments, 120);
        });

        uploadFileInput.addEventListener("change", () => {
            const file = uploadFileInput.files[0];

            selectedFileName.textContent = file
                ? file.name
                : "No file selected";
        });

        uploadForm.addEventListener("submit", uploadContractorDocument);

        documentsBody.addEventListener("click", async event => {
            const target = event.target;

            if (!(target instanceof Element)) return;

            const button = target.closest(".contractor-download-btn");

            if (!button || button.disabled) return;

            await downloadContractorDocument(button);
        });

        const searchText = new URLSearchParams(window.location.search).get("search");
        if (searchText) documentSearch.value = searchText;

        loadContractorDocuments();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initialize);
    } else {
        initialize();
    }

})();
