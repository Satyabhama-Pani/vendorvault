// Silently wake the backend as soon as login/register loads, so a
// sleeping free-tier instance (Render) starts while the user types
// instead of after they press Sign in. Fire-and-forget: failures are
// ignored, the real sign-in request reports any problem.
(function () {
    "use strict";
    try {
        fetch(`${window.API_BASE_URL}/wake`, { method: "GET" }).catch(() => {});
    } catch (error) {
        /* ignore — wake-up ping only */
    }
})();
