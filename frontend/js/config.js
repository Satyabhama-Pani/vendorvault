// VendorVault API configuration.
//
// Production (Netlify): talks to the deployed Render backend below.
// Local development: when the frontend is served from localhost, it
// automatically talks to a locally running backend instead, so you can
// test changes without touching production:
//   uvicorn app.main:app --reload        (backend on port 8000)
//   python -m http.server 5500 --directory frontend
//
// If the Render service URL ever changes, update PRODUCTION_API_BASE_URL
// here (this is the only place the API URL is defined) and redeploy the
// frontend on Netlify. Remember to also add the Netlify site origin to
// the backend's FRONTEND_ORIGINS environment variable on Render.
(function () {
    "use strict";
    var PRODUCTION_API_BASE_URL = "https://vendorvault-api.onrender.com";
    var LOCAL_API_BASE_URL = "http://127.0.0.1:8000";
    var host = window.location.hostname;
    window.API_BASE_URL =
        host === "localhost" || host === "127.0.0.1" || host === ""
            ? LOCAL_API_BASE_URL
            : PRODUCTION_API_BASE_URL;
})();
