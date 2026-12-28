/*
 * VendorVault read-only demo.
 *
 * This page never talks to the backend: there is no fetch(), no
 * login token and no real data here. Everything below is sample
 * data written in this file, so a reviewer can look around
 * without registering or waiting for admin approval, and
 * nothing they click can change real records.
 */
(function () {
    "use strict";

    // -----------------------------------------
    // Sample data (made up, not real people)
    // -----------------------------------------
    // expiryInDays is counted from today, so the demo always
    // shows a mix of valid, expiring-soon and expired documents
    // no matter when someone opens it. null means no expiry date.
    var contractors = [
        { name: "Aarav Sharma", company: "Sharma Electricals", service: "Electrical", status: "Approved" },
        { name: "Priya Nair", company: "Nair Facility Services", service: "Housekeeping", status: "Approved" },
        { name: "Rohit Verma", company: "Verma Security Solutions", service: "Security", status: "Approved" },
        { name: "Sneha Patel", company: "Patel HVAC Services", service: "Air Conditioning", status: "Approved" },
        { name: "Imran Sheikh", company: "Sheikh Transport Co.", service: "Transport", status: "Approved" },
        { name: "Kavita Singh", company: "Singh Catering Services", service: "Catering", status: "Pending Approval" }
    ];

    var documents = [
        { name: "Electrical Contractor Licence.pdf", contractor: "Aarav Sharma", expiryInDays: 12 },
        { name: "GST Registration Certificate.pdf", contractor: "Aarav Sharma", expiryInDays: 210 },
        { name: "Labour Licence.pdf", contractor: "Priya Nair", expiryInDays: -6 },
        { name: "PF Registration.pdf", contractor: "Priya Nair", expiryInDays: 96 },
        { name: "Security Agency Licence.pdf", contractor: "Rohit Verma", expiryInDays: 24 },
        { name: "Insurance Policy.pdf", contractor: "Sneha Patel", expiryInDays: 150 },
        { name: "Vehicle Fitness Certificate.pdf", contractor: "Imran Sheikh", expiryInDays: 4 },
        { name: "Company PAN Card.pdf", contractor: "Imran Sheikh", expiryInDays: null }
    ];

    // -----------------------------------------
    // Small helpers (same rules as the real app)
    // -----------------------------------------
    function expiryDate(documentItem) {
        if (documentItem.expiryInDays === null) return null;
        var date = new Date();
        date.setHours(0, 0, 0, 0);
        date.setDate(date.getDate() + documentItem.expiryInDays);
        return date;
    }

    // Same rule as documents.js: past = Expired,
    // within 30 days = Expiring Soon, otherwise Valid.
    function documentStatus(documentItem) {
        if (documentItem.expiryInDays === null) return "No Expiry";
        if (documentItem.expiryInDays < 0) return "Expired";
        if (documentItem.expiryInDays <= 30) return "Expiring Soon";
        return "Valid";
    }

    function statusClass(status) {
        if (status === "Valid" || status === "Approved") return "valid";
        if (status === "Expiring Soon" || status === "Pending Approval") return "expiring-soon";
        if (status === "Expired") return "expired";
        return "no-expiry";
    }

    function formatDate(date) {
        if (!date) return "No expiry date";
        return date.toLocaleDateString("en-IN", {
            day: "2-digit",
            month: "short",
            year: "numeric"
        });
    }

    function statusPill(status) {
        return '<span class="contractor-status ' + statusClass(status) + '">' +
            status + "</span>";
    }

    function documentCountFor(contractorName) {
        return documents.filter(function (documentItem) {
            return documentItem.contractor === contractorName;
        }).length;
    }

    // -----------------------------------------
    // Dashboard
    // -----------------------------------------
    function renderDashboard() {
        var expiring = documents.filter(function (d) {
            return documentStatus(d) === "Expiring Soon";
        }).length;
        var expired = documents.filter(function (d) {
            return documentStatus(d) === "Expired";
        }).length;
        var valid = documents.filter(function (d) {
            return documentStatus(d) === "Valid";
        }).length;

        document.getElementById("demo-total-contractors").textContent = contractors.length;
        document.getElementById("demo-total-documents").textContent = documents.length;
        document.getElementById("demo-expiring-documents").textContent = expiring;
        document.getElementById("demo-valid-documents").textContent = valid;

        document.getElementById("demo-attention-text").textContent =
            expired + " expired and " + expiring +
            " expiring within 30 days. Review them before they lapse.";

        var recentContractors = document.getElementById("demo-recent-contractors");
        recentContractors.classList.remove("empty-state");
        recentContractors.innerHTML = contractors.slice(0, 4).map(function (contractor) {
            return '<div class="contractor-item">' +
                '<div class="contractor-avatar">' + contractor.name.charAt(0) + "</div>" +
                '<div class="contractor-details"><h4>' + contractor.name + "</h4>" +
                "<p>" + contractor.company + "</p></div>" +
                '<span class="contractor-service">' + contractor.service + "</span></div>";
        }).join("");

        var recentDocuments = document.getElementById("demo-recent-documents");
        recentDocuments.classList.remove("empty-state");
        recentDocuments.innerHTML = documents.slice(0, 4).map(function (documentItem) {
            return '<div class="document-item">' +
                '<div class="document-avatar"><span>PDF</span></div>' +
                '<div class="document-details"><h4>' + documentItem.name + "</h4>" +
                "<p>" + documentItem.contractor + "</p>" +
                "<span>Expires: " + formatDate(expiryDate(documentItem)) + "</span></div>" +
                statusPill(documentStatus(documentItem)) + "</div>";
        }).join("");
    }

    // -----------------------------------------
    // Contractors and documents tables
    // -----------------------------------------
    function renderContractors(searchText) {
        var rows = contractors.filter(function (contractor) {
            var text = (contractor.name + " " + contractor.company + " " +
                contractor.service).toLowerCase();
            return text.indexOf(searchText) !== -1;
        });

        document.getElementById("demo-contractor-count").textContent =
            rows.length + (rows.length === 1 ? " contractor" : " contractors");

        document.getElementById("demo-contractors-body").innerHTML =
            rows.length === 0
                ? '<tr><td colspan="5" class="table-message">No sample contractors match your search.</td></tr>'
                : rows.map(function (contractor) {
                    return "<tr><td><strong>" + contractor.name + "</strong></td>" +
                        "<td>" + contractor.company + "</td>" +
                        "<td>" + contractor.service + "</td>" +
                        "<td>" + documentCountFor(contractor.name) + "</td>" +
                        "<td>" + statusPill(contractor.status) + "</td></tr>";
                }).join("");
    }

    function renderDocuments(searchText) {
        var rows = documents.filter(function (documentItem) {
            var text = (documentItem.name + " " + documentItem.contractor).toLowerCase();
            return text.indexOf(searchText) !== -1;
        });

        document.getElementById("demo-document-count").textContent =
            rows.length + (rows.length === 1 ? " document" : " documents");

        document.getElementById("demo-documents-body").innerHTML =
            rows.length === 0
                ? '<tr><td colspan="4" class="table-message">No sample documents match your search.</td></tr>'
                : rows.map(function (documentItem) {
                    return "<tr><td><strong>" + documentItem.name + "</strong></td>" +
                        "<td>" + documentItem.contractor + "</td>" +
                        "<td>" + formatDate(expiryDate(documentItem)) + "</td>" +
                        "<td>" + statusPill(documentStatus(documentItem)) + "</td></tr>";
                }).join("");
    }

    // -----------------------------------------
    // Expiry list and notifications
    // -----------------------------------------
    function renderExpiry() {
        // Soonest expiry first; documents with no expiry go last.
        var sorted = documents.slice().sort(function (a, b) {
            var aDays = a.expiryInDays === null ? 99999 : a.expiryInDays;
            var bDays = b.expiryInDays === null ? 99999 : b.expiryInDays;
            return aDays - bDays;
        });

        document.getElementById("demo-expiry-body").innerHTML = sorted.map(function (documentItem) {
            var daysText = "—";
            if (documentItem.expiryInDays !== null) {
                daysText = documentItem.expiryInDays < 0
                    ? Math.abs(documentItem.expiryInDays) + " days ago"
                    : "in " + documentItem.expiryInDays + " days";
            }
            return "<tr><td><strong>" + documentItem.name + "</strong></td>" +
                "<td>" + documentItem.contractor + "</td>" +
                "<td>" + formatDate(expiryDate(documentItem)) + "</td>" +
                "<td>" + daysText + "</td>" +
                "<td>" + statusPill(documentStatus(documentItem)) + "</td></tr>";
        }).join("");
    }

    function renderNotifications() {
        // In the real app these come from the backend. Here they
        // are built from the sample documents that need attention.
        var alerts = documents.filter(function (documentItem) {
            var status = documentStatus(documentItem);
            return status === "Expired" || status === "Expiring Soon";
        });

        var count = document.getElementById("demo-notification-count");
        count.textContent = alerts.length;
        count.hidden = alerts.length === 0;

        document.getElementById("demo-notification-list").innerHTML =
            alerts.map(function (documentItem) {
                var status = documentStatus(documentItem);
                var when = documentItem.expiryInDays < 0
                    ? "expired " + Math.abs(documentItem.expiryInDays) + " days ago"
                    : "expires in " + documentItem.expiryInDays + " days";
                return '<div class="notification-item unread"><strong>' +
                    documentItem.name + "</strong><span>" +
                    documentItem.contractor + " — " + when +
                    " (" + status + ")</span></div>";
            }).join("");
    }

    // -----------------------------------------
    // Switching between demo views
    // -----------------------------------------
    var viewTitles = {
        dashboard: ["Dashboard", "Sample overview"],
        contractors: ["Contractors", "Approvals and contractor records, in one place."],
        documents: ["Documents", "Every contractor PDF, linked to its record."],
        expiry: ["Expiry Management", "Valid, expiring-soon and expired documents."]
    };

    function showView(viewName) {
        Object.keys(viewTitles).forEach(function (name) {
            document.getElementById("demo-view-" + name).hidden = name !== viewName;
        });

        document.querySelectorAll("[data-demo-view]").forEach(function (button) {
            var isActive = button.getAttribute("data-demo-view") === viewName;
            button.classList.toggle("active", isActive);
            if (isActive) {
                button.setAttribute("aria-current", "page");
            } else {
                button.removeAttribute("aria-current");
            }
        });

        document.getElementById("demo-page-title").textContent = viewTitles[viewName][0];
        document.getElementById("demo-page-subtitle").textContent = viewTitles[viewName][1];
    }

    document.querySelectorAll("[data-demo-view]").forEach(function (button) {
        button.addEventListener("click", function () {
            showView(button.getAttribute("data-demo-view"));
        });
    });

    // Search boxes only filter the sample lists above.
    document.getElementById("demo-contractor-search").addEventListener("input", function (event) {
        renderContractors(event.target.value.trim().toLowerCase());
    });
    document.getElementById("demo-document-search").addEventListener("input", function (event) {
        renderDocuments(event.target.value.trim().toLowerCase());
    });

    // Notification bell opens/closes the sample panel.
    var bell = document.getElementById("demo-notification-bell");
    var panel = document.getElementById("demo-notification-panel");
    bell.addEventListener("click", function () {
        panel.hidden = !panel.hidden;
        bell.setAttribute("aria-expanded", panel.hidden ? "false" : "true");
    });

    renderDashboard();
    renderContractors("");
    renderDocuments("");
    renderExpiry();
    renderNotifications();
    showView("dashboard");
})();
