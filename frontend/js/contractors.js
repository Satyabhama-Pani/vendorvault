
(function () {
    "use strict";

    const API_BASE_URL = "http://127.0.0.1:8000";

    // =========================================
    // DOM ELEMENTS
    // =========================================

    const tableBody = document.getElementById("contractors-table-body");
    const searchInput = document.getElementById("contractor-search");
    const contractorCount = document.getElementById("contractor-count");

    const addContractorBtn = document.getElementById("add-contractor-btn");
    const contractorModal = document.getElementById("contractor-modal");
    const closeModalBtn = document.getElementById("close-modal-btn");
    const cancelModalBtn = document.getElementById("cancel-modal-btn");
    const contractorForm = document.getElementById("contractor-form");

    const modalTitle = document.getElementById("modal-title");
    const modalDescription = document.getElementById("modal-description");
    const submitBtn = document.getElementById("save-contractor-btn");

    const nameInput = document.getElementById("contractor-name");
    const companyInput = document.getElementById("company-name");
    const emailInput = document.getElementById("contractor-email");
    const phoneInput = document.getElementById("contractor-phone");
    const serviceInput = document.getElementById("service-type");

    let contractors = [];
    let isSaving = false;

    // =========================================
    // NOTIFICATION HELPERS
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
            window.location.replace("login.html");
            return null;
        }

        return {
            Authorization: `Bearer ${token}`
        };
    }

    // =========================================
    // API RESPONSE HANDLING
    // =========================================

    async function readResponse(response) {
        const text = await response.text();

        if (!text) {
            return {};
        }

        try {
            return JSON.parse(text);
        } catch {
            return {};
        }
    }

    async function handleUnauthorized(response) {
        if (response.status === 401) {
            sessionStorage.removeItem("access_token");
            sessionStorage.removeItem("user_role");
            window.location.replace("login.html");
            return true;
        }

        return false;
    }

    // =========================================
    // HTML ESCAPING
    // =========================================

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

    // =========================================
    // DISPLAY CONTRACTORS
    // =========================================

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
                        type="button"
                        class="action-btn edit-btn"
                        data-id="${escapeHTML(contractor.id)}"
                        title="Edit contractor"
                    >
                        Edit
                    </button>

                    <button
                        type="button"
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

    // =========================================
    // LOAD CONTRACTORS
    // =========================================

    async function loadContractors() {
        const headers = getAuthHeaders();
        if (!headers) return;

        tableBody.innerHTML = `
            <tr>
                <td colspan="7" class="table-message">
                    Loading contractors...
                </td>
            </tr>
        `;

        try {
            const response = await fetch(`${API_BASE_URL}/contractors`, {
                method: "GET",
                headers
            });

            if (await handleUnauthorized(response)) return;

            const result = await readResponse(response);

            if (!response.ok) {
                throw new Error(
                    result.detail || "Failed to load contractors."
                );
            }

            if (!Array.isArray(result)) {
                throw new Error("Invalid contractor data received.");
            }

            contractors = result;
            displayContractors(contractors);

        } catch (error) {
            console.error("Contractor loading error:", error);

            tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="table-message">
                        Unable to load contractors. Please try again.
                    </td>
                </tr>
            `;

            contractorCount.textContent = "Unable to load";
        }
    }

    // =========================================
    // MODAL CONTROLS
    // =========================================

    function openContractorModal() {
        modalTitle.textContent = "Add New Contractor";
        modalDescription.textContent = "Enter contractor details below.";

        contractorForm.reset();
        delete contractorForm.dataset.editId;

        submitBtn.textContent = "Save Contractor";
        submitBtn.disabled = false;

        contractorModal.classList.add("active");
        contractorModal.setAttribute("aria-hidden", "false");
        document.body.style.overflow = "hidden";

        nameInput.focus();
    }

    function closeContractorModal() {
        contractorModal.classList.remove("active");
        contractorModal.setAttribute("aria-hidden", "true");
        document.body.style.overflow = "";
    }

    function editContractor(contractorId) {
        const contractor = contractors.find(
            item => Number(item.id) === contractorId
        );

        if (!contractor) {
            notify("Contractor not found.", "error");
            return;
        }

        modalTitle.textContent = "Edit Contractor";
        modalDescription.textContent = "Update contractor details below.";

        nameInput.value = contractor.name || "";
        companyInput.value = contractor.company_name || "";
        emailInput.value = contractor.email || "";
        phoneInput.value = contractor.phone || "";
        serviceInput.value = contractor.service_type || "";

        contractorForm.dataset.editId = contractorId;

        submitBtn.textContent = "Update Contractor";

        contractorModal.classList.add("active");
        contractorModal.setAttribute("aria-hidden", "false");
        document.body.style.overflow = "hidden";
    }

    // =========================================
    // DELETE CONTRACTOR
    // =========================================

    async function deleteContractor(contractorId, button) {
        const confirmed = await confirmAction(
            "Are you sure you want to delete this contractor?"
        );

        if (!confirmed) return;

        const headers = getAuthHeaders();
        if (!headers) return;

        button.disabled = true;

        try {
            const response = await fetch(
                `${API_BASE_URL}/contractors/${contractorId}`,
                {
                    method: "DELETE",
                    headers
                }
            );

            if (await handleUnauthorized(response)) return;

            const result = await readResponse(response);

            if (!response.ok) {
                notify(
                    result.detail || "Unable to delete contractor.",
                    "error"
                );
                return;
            }

            notify("Contractor deleted successfully!");

            await loadContractors();

        } catch (error) {
            console.error("Delete contractor error:", error);
            notify("Unable to connect to the server.", "error");

        } finally {
            button.disabled = false;
        }
    }

    // =========================================
    // TABLE ACTION EVENTS
    // =========================================

    tableBody.addEventListener("click", async function (event) {
        const target = event.target;

        if (!(target instanceof Element)) return;

        const editButton = target.closest(".edit-btn");
        const deleteButton = target.closest(".delete-btn");

        if (editButton) {
            const contractorId = Number(editButton.dataset.id);

            if (!Number.isSafeInteger(contractorId) || contractorId <= 0) {
                notify("Invalid contractor ID.", "error");
                return;
            }

            editContractor(contractorId);
            return;
        }

        if (deleteButton) {
            const contractorId = Number(deleteButton.dataset.id);

            if (!Number.isSafeInteger(contractorId) || contractorId <= 0) {
                notify("Invalid contractor ID.", "error");
                return;
            }

            await deleteContractor(contractorId, deleteButton);
        }
    });

    // =========================================
    // SEARCH CONTRACTORS
    // =========================================

    searchInput.addEventListener("input", function () {
        const searchTerm = this.value.trim().toLowerCase();

        const filteredContractors = contractors.filter(contractor => {
            return (
                String(contractor.name || "").toLowerCase().includes(searchTerm) ||
                String(contractor.company_name || "").toLowerCase().includes(searchTerm) ||
                String(contractor.email || "").toLowerCase().includes(searchTerm) ||
                String(contractor.phone || "").toLowerCase().includes(searchTerm) ||
                String(contractor.service_type || "").toLowerCase().includes(searchTerm)
            );
        });

        displayContractors(filteredContractors);
    });

    // =========================================
    // ADD / UPDATE CONTRACTOR
    // =========================================

    contractorForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        if (isSaving) return;

        const editId = contractorForm.dataset.editId;
        const isEditing = Boolean(editId);

        const headers = getAuthHeaders();
        if (!headers) return;

        const payload = {
            name: nameInput.value.trim(),
            company_name: companyInput.value.trim() || null,
            email: emailInput.value.trim() || null,
            phone: phoneInput.value.trim() || null,
            service_type: serviceInput.value.trim()
        };

        isSaving = true;
        submitBtn.disabled = true;
        submitBtn.textContent = isEditing ? "Updating..." : "Saving...";

        try {
            const response = await fetch(
                isEditing
                    ? `${API_BASE_URL}/contractors/${editId}`
                    : `${API_BASE_URL}/contractors`,
                {
                    method: isEditing ? "PATCH" : "POST",
                    headers: {
                        ...headers,
                        "Content-Type": "application/json"
                    },
                    body: JSON.stringify(payload)
                }
            );

            if (await handleUnauthorized(response)) return;

            const result = await readResponse(response);

            if (!response.ok) {
                const errorMessage = Array.isArray(result.detail)
                    ? result.detail.map(error => error.msg).join("\n")
                    : result.detail || "Something went wrong.";

                notify(errorMessage, "error");
                return;
            }

            notify(
                isEditing
                    ? "Contractor updated successfully!"
                    : "Contractor added successfully!"
            );

            contractorForm.reset();
            delete contractorForm.dataset.editId;

            closeContractorModal();

            await loadContractors();

        } catch (error) {
            console.error("Contractor operation error:", error);
            notify("Unable to connect to the server.", "error");

        } finally {
            isSaving = false;
            submitBtn.disabled = false;
            submitBtn.textContent = contractorForm.dataset.editId
                ? "Update Contractor"
                : "Save Contractor";
        }
    });

    // =========================================
    // MODAL EVENTS
    // =========================================

    addContractorBtn.addEventListener("click", openContractorModal);
    closeModalBtn.addEventListener("click", closeContractorModal);
    cancelModalBtn.addEventListener("click", closeContractorModal);

    contractorModal.addEventListener("click", function (event) {
        if (event.target === contractorModal) {
            closeContractorModal();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (
            event.key === "Escape" &&
            contractorModal.classList.contains("active")
        ) {
            closeContractorModal();
        }
    });

    // =========================================
    // INITIALIZATION
    // =========================================

    async function initialize() {
        const headers = getAuthHeaders();
        if (!headers) return;

        await loadContractors();

        const urlParams = new URLSearchParams(window.location.search);

        if (urlParams.get("add") === "1") {
            openContractorModal();

            window.history.replaceState(
                {},
                document.title,
                window.location.pathname
            );
        }
    }

    initialize();

})();
