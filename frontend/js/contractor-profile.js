
(function () {
    "use strict";

    const contractorProfileForm = document.getElementById("contractor-profile-form");
    const profileMessage = document.getElementById("profile-form-message");
    const saveButton = document.getElementById("save-profile-btn");

    const fields = {
        name: document.getElementById("profile-name"),
        company: document.getElementById("profile-company"),
        phone: document.getElementById("profile-phone"),
        service: document.getElementById("profile-service")
    };

    let originalContractorProfile = null;
    let isSaving = false;

    function showToastMessage(message, type = "success") {
        if (typeof window.showToast === "function") {
            window.showToast(message, type);
        }
    }

    function setProfileMessage(message, isError = false) {
        if (!profileMessage) return;

        profileMessage.textContent = message;
        profileMessage.classList.toggle("error", isError);
    }

    function isValidObject(value) {
        return value !== null &&
            typeof value === "object" &&
            !Array.isArray(value);
    }

    function populateContractorProfile(profile) {
        if (!isValidObject(profile)) {
            throw new Error("Invalid profile data received.");
        }

        originalContractorProfile = { ...profile };

        fields.name.value = profile.name || "";
        fields.company.value = profile.company_name || "";
        fields.phone.value = profile.phone || "";
        fields.service.value = profile.service_type || "";

        const name = String(profile.name || "Contractor").trim() || "Contractor";
        const initial = name.charAt(0).toUpperCase();

        const headerName = document.getElementById("contractor-header-name");
        const contractorAvatar = document.getElementById("contractor-avatar");
        const profileAvatar = document.getElementById("profile-avatar");
        const displayName = document.getElementById("profile-display-name");
        const contractorId = document.getElementById("contractor-profile-id");

        if (headerName) headerName.textContent = name;
        if (contractorAvatar) contractorAvatar.textContent = initial;
        if (profileAvatar) profileAvatar.textContent = initial;
        if (displayName) displayName.textContent = name;

        if (contractorId) {
            contractorId.textContent = `Contractor ID: ${profile.id ?? "—"}`;
        }
    }

    async function loadContractorProfile() {
        try {
            const result = await contractorApiRequest("/contractor/me");

            if (!result || !isValidObject(result.data)) {
                throw new Error("Invalid profile response received.");
            }

            populateContractorProfile(result.data);

        } catch (error) {
            console.error("Profile loading error:", error);
            setProfileMessage(error.message || "Unable to load profile.", true);
            showToastMessage(error.message || "Unable to load profile.", "error");
        }
    }

    async function handleProfileSubmit(event) {
        event.preventDefault();

        if (isSaving) return;

        if (!originalContractorProfile) {
            setProfileMessage("Profile is not loaded yet. Please refresh the page.", true);
            return;
        }

        if (!contractorProfileForm.reportValidity()) return;

        const payload = {
            name: fields.name.value.trim(),
            company_name: fields.company.value.trim() || null,
            phone: fields.phone.value.trim() || null,
            service_type: fields.service.value.trim()
        };

        if (!payload.name) {
            setProfileMessage("Name is required.", true);
            fields.name.focus();
            return;
        }

        // Backend does not accept null for service_type.
        if (!payload.service_type) {
            setProfileMessage("Service type is required.", true);
            fields.service.focus();
            return;
        }

        const changedPayload = {};

        Object.entries(payload).forEach(([key, value]) => {
            const oldValue = originalContractorProfile[key] ?? null;

            if (value !== oldValue) {
                changedPayload[key] = value;
            }
        });

        if (Object.keys(changedPayload).length === 0) {
            setProfileMessage("There are no changes to save.");
            return;
        }

        isSaving = true;
        saveButton.disabled = true;
        saveButton.textContent = "Saving...";
        setProfileMessage("");

        try {
            const result = await contractorApiRequest("/contractor/me", {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(changedPayload)
            });

            if (!result || !isValidObject(result.data)) {
                throw new Error("Invalid profile update response.");
            }

            populateContractorProfile(result.data);

            setProfileMessage("Your profile has been updated successfully.");
            showToastMessage("Profile updated successfully.");

        } catch (error) {
            console.error("Profile update error:", error);
            setProfileMessage(error.message || "Unable to update profile.", true);
            showToastMessage(error.message || "Unable to update profile.", "error");

        } finally {
            isSaving = false;
            saveButton.disabled = false;
            saveButton.textContent = "Save Changes";
        }
    }

    function initialize() {
        if (
            !contractorProfileForm ||
            !saveButton ||
            !fields.name ||
            !fields.company ||
            !fields.phone ||
            !fields.service
        ) {
            console.error("Contractor profile: Required HTML elements are missing.");
            return;
        }

        contractorProfileForm.addEventListener("submit", handleProfileSubmit);
        loadContractorProfile();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", initialize);
    } else {
        initialize();
    }

})();
