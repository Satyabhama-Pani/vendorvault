/*
 * VendorVault slideable sidebar (Pass 6)
 * Desktop: hamburger collapses the sidebar to an icon rail.
 * Mobile/tablet (<=900px): sidebar is an off-canvas drawer
 * with overlay. Desktop state is remembered in localStorage.
 * Loaded in <head> so the saved state applies before first paint.
 */
(function () {
    "use strict";

    var STORAGE_KEY = "vendorvault_sidebar_collapsed";
    var MOBILE_QUERY = "(max-width: 900px)";

    function isMobile() {
        return window.matchMedia(MOBILE_QUERY).matches;
    }

    function savedCollapsed() {
        try {
            return window.localStorage.getItem(STORAGE_KEY) === "1";
        } catch (error) {
            return false;
        }
    }

    // Apply before paint to avoid a flash of the wrong width.
    if (!isMobile() && savedCollapsed()) {
        document.documentElement.setAttribute("data-sidebar", "collapsed");
    }

    document.addEventListener("DOMContentLoaded", function () {
        var sidebar = document.getElementById("app-sidebar");
        var toggle = document.querySelector(".sidebar-toggle");
        if (!sidebar || !toggle) return;

        var overlay = document.createElement("div");
        overlay.className = "sidebar-overlay";
        overlay.hidden = true;
        document.body.appendChild(overlay);

        // Tooltips for the icon rail come from the visible labels.
        sidebar.querySelectorAll(".nav-link, .sidebar-logout").forEach(function (item) {
            var label = item.querySelector("span");
            if (label && label.textContent.trim() && !item.getAttribute("title")) {
                item.setAttribute("title", label.textContent.trim());
            }
            if (label && label.textContent.trim() && !item.getAttribute("aria-label")) {
                item.setAttribute("aria-label", label.textContent.trim());
            }
        });

        function syncToggle() {
            var expanded = isMobile()
                ? document.body.classList.contains("sidebar-open")
                : document.documentElement.getAttribute("data-sidebar") !== "collapsed";
            toggle.setAttribute("aria-expanded", expanded ? "true" : "false");
            toggle.setAttribute(
                "aria-label",
                expanded ? "Close navigation menu" : "Open navigation menu"
            );
        }

        function closeDrawer(returnFocus) {
            document.body.classList.remove("sidebar-open");
            overlay.hidden = true;
            document.body.classList.remove("sidebar-no-scroll");
            syncToggle();
            if (returnFocus) toggle.focus();
        }

        function openDrawer() {
            document.body.classList.add("sidebar-open");
            overlay.hidden = false;
            document.body.classList.add("sidebar-no-scroll");
            syncToggle();
        }

        toggle.addEventListener("click", function () {
            if (isMobile()) {
                if (document.body.classList.contains("sidebar-open")) {
                    closeDrawer(false);
                } else {
                    openDrawer();
                }
                return;
            }
            var collapsed =
                document.documentElement.getAttribute("data-sidebar") === "collapsed";
            if (collapsed) {
                document.documentElement.removeAttribute("data-sidebar");
            } else {
                document.documentElement.setAttribute("data-sidebar", "collapsed");
            }
            try {
                window.localStorage.setItem(STORAGE_KEY, collapsed ? "0" : "1");
            } catch (error) {
                /* storage unavailable: state lasts for this page only */
            }
            syncToggle();
        });

        overlay.addEventListener("click", function () {
            closeDrawer(true);
        });

        sidebar.addEventListener("click", function (event) {
            if (isMobile() && event.target.closest(".nav-link")) {
                closeDrawer(false);
            }
        });

        document.addEventListener("keydown", function (event) {
            if (
                event.key === "Escape" &&
                isMobile() &&
                document.body.classList.contains("sidebar-open")
            ) {
                closeDrawer(true);
            }
        });

        window.matchMedia(MOBILE_QUERY).addEventListener("change", function () {
            closeDrawer(false);
            if (!isMobile() && savedCollapsed()) {
                document.documentElement.setAttribute("data-sidebar", "collapsed");
            }
            syncToggle();
        });

        syncToggle();
    });
})();
