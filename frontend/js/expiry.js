
(function () {
    "use strict";

    const API_BASE_URL = window.API_BASE_URL;

    // =========================================
    // DOM ELEMENTS
    // =========================================

    const tableBody = document.getElementById("expiry-table-body");

    const expiryTotal = document.getElementById("expiry-total");
    const expiryValid = document.getElementById("expiry-valid");
    const expirySoon = document.getElementById("expiry-soon");
    const expiryExpired = document.getElementById("expiry-expired");
    const generateRemindersBtn = document.getElementById(
    "generate-reminders-btn"
    );
    const expiryModal = document.getElementById("expiry-modal");
    const expiryForm = document.getElementById("expiry-form");
    const newExpiryInput = document.getElementById("new-expiry-date");

    const closeExpiryBtn = document.getElementById("close-expiry-modal");
    const cancelExpiryBtn = document.getElementById("cancel-expiry-update");
    const saveExpiryBtn = document.getElementById("save-expiry-btn");

    let selectedDocumentId = null;
    let isUpdating = false;

    // =========================================
    // NOTIFICATION
    // =========================================

    function notify(message, type = "success") {
        if (typeof window.showToast === "function") {
            window.showToast(message, type);
        } else {
            alert(message);
        }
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
        return String(value ?? "").replace(/[&<>"']/g, character => {
            return {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#39;"
            }[character];
        });
    }

    // =========================================
    // DATE FORMATTING
    // =========================================

    function formatDate(date) {
        if (!date) return "—";

        const datePattern = /^\d{4}-\d{2}-\d{2}$/;

        if (!datePattern.test(date)) {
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

    // =========================================
    // LOAD EXPIRY RECORDS
    // =========================================

    async function loadExpiryRecords() {
        const headers = getAuthHeaders();
        if (!headers) return;

        tableBody.innerHTML = `
            <tr>
                <td colspan="6" class="table-message">
                    Loading expiry records...
                </td>
            </tr>
        `;

        try {
            const response = await fetch(
                `${API_BASE_URL}/documents/expiry-status`,
                {
                    method: "GET",
                    headers
                }
            );

            if (await handleUnauthorized(response)) return;

            const data = await readResponse(response);

            if (!response.ok) {
                throw new Error(
                    window.detailText(data.detail, "Could not load expiry records.")
                );
            }

            if (
                !data ||
                !Array.isArray(data.expired) ||
                !Array.isArray(data.expiring_soon) ||
                !Array.isArray(data.valid)
            ) {
                throw new Error("Invalid expiry data received from server.");
            }

            const expired = data.expired.map(doc => ({
                ...doc,
                status: "Expired"
            }));

            const expiringSoon = data.expiring_soon.map(doc => ({
                ...doc,
                status: "Expiring Soon"
            }));

            const valid = data.valid.map(doc => ({
                ...doc,
                status: "Valid"
            }));

            const records = [...expired, ...expiringSoon, ...valid];

            expiryTotal.textContent = records.length;
            expiryValid.textContent = valid.length;
            expirySoon.textContent = expiringSoon.length;
            expiryExpired.textContent = expired.length;

            displayExpiryRecords(records);

        } catch (error) {
            console.error("Expiry loading error:", error);

            tableBody.innerHTML = `
                <tr>
                    <td colspan="6" class="table-message">
                        ${escapeHTML(error.message)}
                    </td>
                </tr>
            `;
        }
    }

    // =========================================
    // DISPLAY EXPIRY RECORDS
    // =========================================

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

        tableBody.innerHTML = records.map(doc => `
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
                        type="button"
                        class="action-btn edit-expiry-btn"
                        data-id="${escapeHTML(doc.id)}"
                        data-expiry="${escapeHTML(doc.expiry_date || "")}">
                        Update
                    </button>
                </td>
            </tr>
        `).join("");
    }

    // =========================================
    // OPEN MODAL
    // =========================================

    function openExpiryModal(documentId, expiryDate, documentName) {
        selectedDocumentId = documentId;

        newExpiryInput.value = expiryDate || "";

        const description = document.getElementById(
            "expiry-modal-description"
        );
        if (description) {
            description.textContent = documentName
                ? `Change the expiry date for "${documentName}".`
                : "Change the expiry date for this document.";
        }

        expiryModal.classList.add("active");
        expiryModal.setAttribute("aria-hidden", "false");

        document.body.style.overflow = "hidden";

        newExpiryInput.focus();
    }

    // =========================================
    // CLOSE MODAL
    // =========================================

    function closeExpiryModal() {
        if (isUpdating) return;

        expiryModal.classList.remove("active");
        expiryModal.setAttribute("aria-hidden", "true");

        document.body.style.overflow = "";

        expiryForm.reset();
        selectedDocumentId = null;
    }

    // =========================================
    // TABLE CLICK EVENTS
    // =========================================

    tableBody.addEventListener("click", function (event) {
        const target = event.target;

        if (!(target instanceof Element)) return;

        const updateButton = target.closest(".edit-expiry-btn");

        if (!updateButton) return;

        const documentId = Number(updateButton.dataset.id);

        if (!Number.isSafeInteger(documentId) || documentId <= 0) {
            notify("Invalid document ID.", "error");
            return;
        }

        openExpiryModal(
            documentId,
            updateButton.dataset.expiry,
            updateButton.closest("tr")
                ?.querySelector("strong")?.textContent?.trim()
        );
    });

    // =========================================
    // MODAL EVENTS
    // =========================================

    closeExpiryBtn.addEventListener("click", closeExpiryModal);
    cancelExpiryBtn.addEventListener("click", closeExpiryModal);

    expiryModal.addEventListener("click", function (event) {
        if (event.target === expiryModal) {
            closeExpiryModal();
        }
    });

    document.addEventListener("keydown", function (event) {
        if (
            event.key === "Escape" &&
            expiryModal.classList.contains("active")
        ) {
            closeExpiryModal();
        }
    });


    // =========================================
    // GENERATE EXPIRY REMINDERS
    // =========================================

    async function generateExpiryReminders() {
        const headers = getAuthHeaders();
        if (!headers) return;

        if (generateRemindersBtn.disabled) return;

        generateRemindersBtn.disabled = true;
        const generateLabel = generateRemindersBtn.querySelector("span");
        if (generateLabel) generateLabel.textContent = "Generating...";

        try {
            const response = await fetch(
                `${API_BASE_URL}/notifications/generate-reminders`,
                {
                    method: "POST",
                    headers
                }
            );

            if (await handleUnauthorized(response)) return;

            const result = await readResponse(response);

            if (!response.ok) {
                throw new Error(
                    window.detailText(result.detail, "Could not generate reminders.")
                );
            }

            const count = Number(result.created_count ?? 0);

            if (count > 0) {
                notify(
                    `${count} expiry reminder${count === 1 ? "" : "s"} created. They are in the notification bell on the dashboard.`
                );
            } else {
                notify(
                    "No new reminders. Reminders for documents expiring within 30 days may already exist.",
                    "info"
                );
            }

        } catch (error) {
            console.error("Reminder generation error:", error);
            notify(error.message, "error");

        } finally {
            generateRemindersBtn.disabled = false;
            const generateLabel = generateRemindersBtn.querySelector("span");
            if (generateLabel) generateLabel.textContent = "Generate Reminders";
        }
    }

    generateRemindersBtn.addEventListener(
        "click",
        generateExpiryReminders
    );

    // =========================================
    // UPDATE EXPIRY DATE
    // =========================================

    async function updateDocumentExpiry(documentId, expiryDate) {
        const headers = getAuthHeaders();
        if (!headers) return;

        const response = await fetch(
            `${API_BASE_URL}/documents/${documentId}/expiry?expiry_date=${encodeURIComponent(expiryDate)}`,
            {
                method: "PATCH",
                headers
            }
        );

        if (await handleUnauthorized(response)) return;

        const result = await readResponse(response);

        if (!response.ok) {
            throw new Error(
                window.detailText(result.detail, "Could not update expiry date.")
            );
        }

        closeExpiryModalAfterSuccess();

        notify("Expiry date updated successfully!");

        await loadExpiryRecords();
    }

    function closeExpiryModalAfterSuccess() {
        expiryModal.classList.remove("active");
        expiryModal.setAttribute("aria-hidden", "true");

        document.body.style.overflow = "";

        expiryForm.reset();
        selectedDocumentId = null;
    }

    // =========================================
    // FORM SUBMISSION
    // =========================================

    expiryForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        if (isUpdating || !selectedDocumentId) return;

        const expiryDate = newExpiryInput.value;

        if (!expiryDate) {
            notify("Please select an expiry date.", "error");
            return;
        }

        if (!/^\d{4}-\d{2}-\d{2}$/.test(expiryDate)) {
            notify("Invalid expiry date.", "error");
            return;
        }

        isUpdating = true;

        saveExpiryBtn.disabled = true;
        saveExpiryBtn.textContent = "Updating...";

        closeExpiryBtn.disabled = true;
        cancelExpiryBtn.disabled = true;

        try {
            await updateDocumentExpiry(
                selectedDocumentId,
                expiryDate
            );

        } catch (error) {
            console.error("Expiry update error:", error);
            notify(error.message, "error");

        } finally {
            isUpdating = false;

            saveExpiryBtn.disabled = false;
            saveExpiryBtn.textContent = "Update Date";

            closeExpiryBtn.disabled = false;
            cancelExpiryBtn.disabled = false;
        }
    });

    // =========================================
    // INITIALIZATION
    // =========================================

    loadExpiryRecords();

})();
