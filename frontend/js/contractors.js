
const API_BASE_URL = "http://127.0.0.1:8000";

const tableBody = document.getElementById("contractors-table-body");
const searchInput = document.getElementById("contractor-search");
const contractorCount = document.getElementById("contractor-count");

let contractors = [];

// Escape HTML to prevent unsafe HTML injection
function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => {
        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        };

        return entities[character];
    });
}


// Load contractors from backend
async function loadContractors() {
    try {
        tableBody.innerHTML = `
            <tr>
                <td colspan="7" class="table-message">
                    Loading contractors...
                </td>
            </tr>
        `;

        const response = await fetch(`${API_BASE_URL}/contractors`);

        if (!response.ok) {
            throw new Error("Failed to fetch contractors");
        }

        contractors = await response.json();

        displayContractors(contractors);

    } catch (error) {
        console.error("Contractor loading error:", error);

        tableBody.innerHTML = `
            <tr>
                <td colspan="7" class="table-message">
                    Unable to load contractors. Please check the backend server.
                </td>
            </tr>
        `;

        contractorCount.textContent = "Unable to load";
    }
}


// Display contractors in table
function displayContractors(data) {

    contractorCount.textContent =
        `${data.length} contractor${data.length !== 1 ? "s" : ""}`;

    if (data.length === 0) {
        tableBody.innerHTML = `
            <tr>
                <td colspan="7" class="table-message">
                    No contractors found.
                </td>
            </tr>
        `;
        return;
    }

    tableBody.innerHTML = data.map(contractor => `
        <tr>
            <td>#${escapeHTML(contractor.id)}</td>

            <td>
                <strong>${escapeHTML(contractor.name)}</strong>
            </td>

            <td>${escapeHTML(contractor.company_name || "—")}</td>

            <td>${escapeHTML(contractor.email || "—")}</td>

            <td>${escapeHTML(contractor.phone || "—")}</td>

            <td>${escapeHTML(contractor.service_type)}</td>

            <td>
                <button
                    class="action-btn edit-btn"
                    data-id="${escapeHTML(contractor.id)}"
                    title="Edit contractor"
                >
                    Edit
                </button>

                <button
    class="action-btn delete-btn"
    data-id="${escapeHTML(contractor.id)}"
    title="Delete contractor"
>
    Delete
</button>
            </td>
        </tr>
    `).join("");
}

// Handle Edit button clicks
tableBody.addEventListener("click", async function (event) {

    // EDIT CONTRACTOR
    const editButton = event.target.closest(".edit-btn");

    if (editButton) {

        const contractorId = Number(editButton.dataset.id);

        const contractor = contractors.find(
            item => item.id === contractorId
        );

        if (!contractor) {
            showToast("Contractor not found.", "error");
            return;
        }

        modalTitle.textContent = "Edit Contractor";
        modalDescription.textContent = "Update contractor details below.";

        document.getElementById("contractor-name").value = contractor.name;
        document.getElementById("company-name").value = contractor.company_name || "";
        document.getElementById("contractor-email").value = contractor.email || "";
        document.getElementById("contractor-phone").value = contractor.phone || "";
        document.getElementById("service-type").value = contractor.service_type;

        contractorForm.dataset.editId = contractorId;

        document.getElementById("save-contractor-btn").textContent =
            "Update Contractor";

        contractorModal.classList.add("active");
        contractorModal.setAttribute("aria-hidden", "false");
        document.body.style.overflow = "hidden";

        return;
    }


    // DELETE CONTRACTOR
    const deleteButton = event.target.closest(".delete-btn");

    if (deleteButton) {

        const contractorId = Number(deleteButton.dataset.id);

        const confirmed = await showConfirm(
            "Are you sure you want to delete this contractor?"
        );

        if (!confirmed) return;

        try {

            const response = await fetch(
                `${API_BASE_URL}/contractors/${contractorId}`,
                {
                    method: "DELETE"
                }
            );

            const result = await response.json();

            if (!response.ok) {
                showToast(result.detail || "Unable to delete contractor.", "error");
                return;
            }

            showToast("Contractor deleted successfully!");

            await loadContractors();

        } catch (error) {

            console.error("Delete error:", error);
            showToast("Unable to connect to the server.", "error");

        }
    }

});

// Search contractors
searchInput.addEventListener("input", function () {

    const searchTerm = this.value.trim().toLowerCase();

    const filteredContractors = contractors.filter(contractor => {

        return (
            (contractor.name || "").toLowerCase().includes(searchTerm) ||
            (contractor.company_name || "").toLowerCase().includes(searchTerm) ||
            (contractor.service_type || "").toLowerCase().includes(searchTerm)
        );

    });

    displayContractors(filteredContractors);
});


// Load data when page opens
document.addEventListener("DOMContentLoaded", loadContractors);


// =========================================
// ADD CONTRACTOR MODAL CONTROLS
// =========================================

const addContractorBtn = document.getElementById("add-contractor-btn");
const contractorModal = document.getElementById("contractor-modal");
const closeModalBtn = document.getElementById("close-modal-btn");
const cancelModalBtn = document.getElementById("cancel-modal-btn");
const contractorForm = document.getElementById("contractor-form");

const modalTitle = document.getElementById("modal-title");
const modalDescription = document.getElementById("modal-description");
// Open modal
function openContractorModal() {
    modalTitle.textContent = "Add New Contractor";
    modalDescription.textContent = "Enter contractor details below.";

    contractorForm.reset();

    contractorModal.classList.add("active");
    contractorModal.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";

    document.getElementById("contractor-name").focus();
}

// Close modal
function closeContractorModal() {
    contractorModal.classList.remove("active");
    contractorModal.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
}

// Open button
addContractorBtn.addEventListener("click", openContractorModal);

// Close button
closeModalBtn.addEventListener("click", closeContractorModal);

// Cancel button
cancelModalBtn.addEventListener("click", closeContractorModal);

// Close when clicking outside modal
contractorModal.addEventListener("click", function (event) {
    if (event.target === contractorModal) {
        closeContractorModal();
    }
});

// Close with Escape key
document.addEventListener("keydown", function (event) {
    if (
        event.key === "Escape" &&
        contractorModal.classList.contains("active")
    ) {
        closeContractorModal();
    }
});

// Temporary form submission prevention
contractorForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    const submitBtn = document.getElementById("save-contractor-btn");
    const editId = contractorForm.dataset.editId;

    const payload = {
        name: document.getElementById("contractor-name").value.trim(),
        company_name: document.getElementById("company-name").value.trim() || null,
        email: document.getElementById("contractor-email").value.trim() || null,
        phone: document.getElementById("contractor-phone").value.trim() || null,
        service_type: document.getElementById("service-type").value.trim()
    };

    submitBtn.disabled = true;
    submitBtn.textContent = editId ? "Updating..." : "Saving...";

    try {
        const response = await fetch(
            editId
                ? `${API_BASE_URL}/contractors/${editId}`
                : `${API_BASE_URL}/contractors`,
            {
                method: editId ? "PATCH" : "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(payload)
            }
        );

        const result = await response.json();

        if (!response.ok) {
            const errorMessage = Array.isArray(result.detail)
                ? result.detail.map(error => error.msg).join("\n")
                : result.detail || "Something went wrong.";

            showToast(errorMessage, "error");
            return;
        }

        showToast(
    editId
        ? "Contractor updated successfully!"
        : "Contractor added successfully!"
);

        contractorForm.reset();
        delete contractorForm.dataset.editId;

        closeContractorModal();
        await loadContractors();

    } catch (error) {
        console.error("Contractor operation failed:", error);
        showToast("Unable to connect to the server.", "error");

    } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Save Contractor";
    }
});


// Automatically open modal when redirected from Dashboard
const urlParams = new URLSearchParams(window.location.search);

if (urlParams.get("add") === "1") {
    openContractorModal();

    // Remove query parameter from browser URL
    window.history.replaceState({}, document.title, window.location.pathname);
}