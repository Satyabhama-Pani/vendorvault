
const API_BASE_URL = "http://127.0.0.1:8000";

const tableBody = document.getElementById("expiry-table-body");

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, function (char) {
        return {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        }[char];
    });
}

function formatDate(date) {
    if (!date) return "—";

    return new Date(date + "T00:00:00").toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric"
    });
}

async function loadExpiryRecords() {

    try {
        const response = await fetch(
            `${API_BASE_URL}/documents/expiry-status`
        );

        if (!response.ok) {
            throw new Error("Could not load expiry records.");
        }

        const data = await response.json();

        const expired = (data.expired || []).map(doc => ({
            ...doc,
            status: "Expired"
        }));

        const expiringSoon = (data.expiring_soon || []).map(doc => ({
            ...doc,
            status: "Expiring Soon"
        }));

        const valid = (data.valid || []).map(doc => ({
            ...doc,
            status: "Valid"
        }));

        const records = [...expired, ...expiringSoon, ...valid];

        document.getElementById("expiry-total").textContent =
            records.length;

        document.getElementById("expiry-valid").textContent =
            valid.length;

        document.getElementById("expiry-soon").textContent =
            expiringSoon.length;

        document.getElementById("expiry-expired").textContent =
            expired.length;

        displayExpiryRecords(records);

    } catch (error) {
        tableBody.innerHTML = `
            <tr>
                <td colspan="6" class="table-message">
                    ${escapeHTML(error.message)}
                </td>
            </tr>
        `;
    }
}


function displayExpiryRecords(records) {

    if (records.length === 0) {
        tableBody.innerHTML = `
            <tr>
                <td colspan="6" class="table-message">
                    No expiry records found.
                </td>
            </tr>
        `;
        return;
    }

    tableBody.innerHTML = records.map(doc => {

        return `
            <tr>
                <td>
                    <strong>${escapeHTML(doc.document_name)}</strong>
                </td>

                <td>${escapeHTML(doc.contractor_name)}</td>

                <td>${formatDate(doc.upload_date)}</td>

                <td>${formatDate(doc.expiry_date)}</td>

                <td>
                    <span class="status-badge">
                        ${escapeHTML(doc.status)}
                    </span>
                </td>

                <td>
                    <button
                        class="action-btn edit-expiry-btn"
                        data-id="${escapeHTML(doc.id)}"
                        data-expiry="${escapeHTML(doc.expiry_date || "")}">
                        Update
                    </button>
                </td>
            </tr>
        `;

    }).join("");
}


const expiryModal = document.getElementById("expiry-modal");
const expiryForm = document.getElementById("expiry-form");
const newExpiryInput = document.getElementById("new-expiry-date");

const closeExpiryBtn = document.getElementById("close-expiry-modal");
const cancelExpiryBtn = document.getElementById("cancel-expiry-update");

const saveExpiryBtn = document.getElementById("save-expiry-btn");

let selectedDocumentId = null;


// Open expiry modal
tableBody.addEventListener("click", function (event) {

    const updateBtn = event.target.closest(".edit-expiry-btn");

    if (!updateBtn) return;

    selectedDocumentId = updateBtn.dataset.id;

    newExpiryInput.value = updateBtn.dataset.expiry || "";

    expiryModal.classList.add("active");
    expiryModal.setAttribute("aria-hidden", "false");

    document.body.style.overflow = "hidden";
});


// Close expiry modal
function closeExpiryModal() {

    expiryModal.classList.remove("active");
    expiryModal.setAttribute("aria-hidden", "true");

    document.body.style.overflow = "";

    expiryForm.reset();
    selectedDocumentId = null;
}


closeExpiryBtn.addEventListener("click", closeExpiryModal);

cancelExpiryBtn.addEventListener("click", closeExpiryModal);


// Close on outside click
expiryModal.addEventListener("click", function (event) {

    if (event.target === expiryModal) {
        closeExpiryModal();
    }
});


// Close on Escape key
document.addEventListener("keydown", function (event) {

    if (event.key === "Escape" && expiryModal.classList.contains("active")) {
        closeExpiryModal();
    }
});


// Submit expiry update
expiryForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    if (!selectedDocumentId) return;

    const expiryDate = newExpiryInput.value;

    if (!expiryDate) {
        showToast("Please select an expiry date.", "error");
        return;
    }

    saveExpiryBtn.disabled = true;
    saveExpiryBtn.textContent = "Updating...";

    try {

        await updateDocumentExpiry(selectedDocumentId, expiryDate);

    } finally {

        saveExpiryBtn.disabled = false;
        saveExpiryBtn.textContent = "Update Date";
    }
});



async function updateDocumentExpiry(documentId, expiryDate) {

    try {

        const response = await fetch(
            `${API_BASE_URL}/documents/${documentId}/expiry?expiry_date=${encodeURIComponent(expiryDate)}`,
            {
                method: "PATCH"
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Could not update expiry date.");
        }

        closeExpiryModal();

        showToast("Expiry date updated successfully!");

        await loadExpiryRecords();

    } catch (error) {

        showToast(error.message, "error");
    }
}



document.addEventListener("DOMContentLoaded", loadExpiryRecords);
