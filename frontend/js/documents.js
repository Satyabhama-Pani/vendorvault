const API_BASE_URL = "http://127.0.0.1:8000";

const tableBody = document.getElementById("documents-table-body");
const documentCount = document.getElementById("document-count");
const searchInput = document.getElementById("document-search");

// Upload modal elements
const uploadDocumentBtn = document.getElementById("upload-document-btn");
const documentModal = document.getElementById("document-modal");
const closeDocumentModalBtn = document.getElementById("close-document-modal");
const cancelDocumentUploadBtn = document.getElementById("cancel-document-upload");
const documentForm = document.getElementById("document-form");
const contractorSelect = document.getElementById("document-contractor");

let documents = [];

// Escape HTML
function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, char => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    })[char]);
}

// Format date
function formatDate(date) {
    if (!date) return "—";

    return new Date(date + "T00:00:00").toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric"
    });
}

// Get document status
function getDocumentStatus(expiryDate) {

    if (!expiryDate) {
        return "No Expiry";
    }

    const today = new Date();
    today.setHours(0, 0, 0, 0);

    const expiry = new Date(expiryDate + "T00:00:00");

    const difference = Math.floor(
        (expiry - today) / (1000 * 60 * 60 * 24)
    );

    if (difference < 0) return "Expired";
    if (difference <= 30) return "Expiring Soon";

    return "Valid";
}

// Update document summary cards
function updateDocumentStats() {

    const total = documents.length;

    let valid = 0;
    let expiring = 0;
    let expired = 0;

    documents.forEach(document => {

        const status = getDocumentStatus(document.expiry_date);

        if (status === "Valid") valid++;
        else if (status === "Expiring Soon") expiring++;
        else if (status === "Expired") expired++;

    });

    document.getElementById("total-documents").textContent = total;
    document.getElementById("valid-documents").textContent = valid;
    document.getElementById("expiring-documents").textContent = expiring;
    document.getElementById("expired-documents").textContent = expired;
}

// Display documents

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

    tableBody.innerHTML = data.map(document => {

        const status = getDocumentStatus(document.expiry_date);

        return `
            <tr>
                <td>#${escapeHTML(document.id)}</td>

                <td>
                    <strong>${escapeHTML(document.document_name)}</strong>
                </td>

                <td>${escapeHTML(document.contractor_name)}</td>

                <td>${formatDate(document.upload_date)}</td>

                <td>${formatDate(document.expiry_date)}</td>

                <td>
                    <span class="status-badge">
                        ${status}
                    </span>
                </td>

                <td>
                    <button class="action-btn download-btn"
                        data-id="${escapeHTML(document.id)}">
                        Download
                    </button>

                    <button class="action-btn delete-btn"
                        data-id="${escapeHTML(document.id)}">
                        Delete
                    </button>
                </td>
            </tr>
        `;
    }).join("");
}


tableBody.addEventListener("click", async function (event) {

    const downloadBtn = event.target.closest(".download-btn");
    const deleteBtn = event.target.closest(".delete-btn");

    // Download document
    if (downloadBtn) {
        const documentId = downloadBtn.dataset.id;

        const link = document.createElement("a");
        link.href = `${API_BASE_URL}/documents/${documentId}/download`;
        link.download = "";
        document.body.appendChild(link);
        link.click();
        link.remove();

        return;
    }

    // Delete document
    if (deleteBtn) {
        const documentId = deleteBtn.dataset.id;

        const confirmed = await showConfirm(
    "Are you sure you want to delete this document?"
);

        if (!confirmed) return;

        try {
            const response = await fetch(
                `${API_BASE_URL}/documents/${documentId}`,
                { method: "DELETE" }
            );

            if (!response.ok) {
                throw new Error("Could not delete document.");
            }

            showToast("Document deleted successfully!");

            await loadDocuments();

        } catch (error) {
            showToast(error.message, "error");
        }
    }
});


// Load documents
async function loadDocuments() {

    try {

        const response = await fetch(`${API_BASE_URL}/documents`);

        if (!response.ok) {
            throw new Error("Failed to load documents.");
        }

        documents = await response.json();
        updateDocumentStats();
        displayDocuments(documents);

    } catch (error) {

        console.error("Documents loading error:", error);

        tableBody.innerHTML = `
            <tr>
                <td colspan="7" class="table-message">
                    Unable to load documents.
                </td>
            </tr>
        `;
    }
}

// Load contractors into dropdown
async function loadContractorsDropdown() {

    contractorSelect.innerHTML = `
        <option value="">Loading contractors...</option>
    `;

    try {

        const response = await fetch(`${API_BASE_URL}/contractors`);

        if (!response.ok) {
            throw new Error("Failed to load contractors.");
        }

        const contractors = await response.json();

        if (contractors.length === 0) {
            contractorSelect.innerHTML = `
                <option value="">No contractors available</option>
            `;
            return;
        }

        contractorSelect.innerHTML = `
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

    } catch (error) {

        console.error("Contractor dropdown error:", error);

        contractorSelect.innerHTML = `
            <option value="">Unable to load contractors</option>
        `;
    }
}

// Search documents
searchInput.addEventListener("input", function () {

    const query = this.value.toLowerCase().trim();

    const filteredDocuments = documents.filter(document =>
        document.document_name.toLowerCase().includes(query) ||
        document.contractor_name.toLowerCase().includes(query) ||
        (document.company_name || "").toLowerCase().includes(query)
    );

    displayDocuments(filteredDocuments);
});

// Initialize
document.addEventListener("DOMContentLoaded", loadDocuments);

// Open upload modal
uploadDocumentBtn.addEventListener("click", async function () {

    documentModal.classList.add("active");
    documentModal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";

    await loadContractorsDropdown();

});

// Close upload modal
function closeDocumentModal() {

    documentModal.classList.remove("active");
    documentModal.setAttribute("aria-hidden", "true");

    document.body.style.overflow = "";
}

closeDocumentModalBtn.addEventListener("click", closeDocumentModal);

cancelDocumentUploadBtn.addEventListener("click", closeDocumentModal);

// Close on outside click
documentModal.addEventListener("click", function (event) {

    if (event.target === documentModal) {
        closeDocumentModal();
    }

});

// Close on Escape
document.addEventListener("keydown", function (event) {

    if (
        event.key === "Escape" &&
        documentModal.classList.contains("active")
    ) {
        closeDocumentModal();
    }

});

// Upload document to backend
documentForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const submitBtn = document.getElementById("save-document-btn");

    const contractorId = contractorSelect.value;
    const documentName = document.getElementById("document-name").value.trim();
    const fileInput = document.getElementById("document-file");
    const expiryDate = document.getElementById("document-expiry").value;

    const file = fileInput.files[0];

    // Basic validation
    if (!contractorId || !documentName || !file) {
        showToast("Please fill all required fields.", "error");
        return;
    }

    // File size validation
    if (file.size > 10 * 1024 * 1024) {
        showToast("File size cannot exceed 10 MB.", "error");
        return;
    }

    // PDF validation
    if (
        file.type !== "application/pdf" ||
        !file.name.toLowerCase().endsWith(".pdf")
    ) {
        showToast("Only PDF files are allowed.", "error");
        return;
    }

    // Prepare multipart form data
    const formData = new FormData();

    formData.append("document_name", documentName);
    formData.append("file", file);

    if (expiryDate) {
        formData.append("expiry_date", expiryDate);
    }

    submitBtn.disabled = true;
    submitBtn.textContent = "Uploading...";

    try {

        const response = await fetch(
            `${API_BASE_URL}/contractors/${contractorId}/documents`,
            {
                method: "POST",
                body: formData
            }
        );

        const result = await response.json();

        if (!response.ok) {

            const errorMessage = Array.isArray(result.detail)
                ? result.detail.map(error => error.msg).join("\n")
                : result.detail || "Document upload failed.";

            showToast(errorMessage, "error");
            return;
        }

        showToast("Document uploaded successfully!");

        documentForm.reset();

        closeDocumentModal();

        await loadDocuments();

    } catch (error) {

        console.error("Document upload error:", error);

        showToast("Unable to connect to the server.", "error");
    } finally {

        submitBtn.disabled = false;
        submitBtn.textContent = "Upload Document";

    }

});