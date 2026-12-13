
const API_BASE_URL = "http://127.0.0.1:8000";

// Login form handling
const loginForm = document.getElementById("loginForm");

if (loginForm) {
    loginForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const emailInput = document.getElementById("email");
        const passwordInput = document.getElementById("password");
        const message = document.getElementById("loginMessage");
        const loginButton = loginForm.querySelector("button[type='submit']");

        if (!emailInput || !passwordInput || !message || !loginButton) {
            console.error("Login form elements are missing.");
            return;
        }

        const email = emailInput.value.trim().toLowerCase();
        const password = passwordInput.value;

        message.style.display = "none";

        // Prevent duplicate submissions
        if (loginButton.disabled) return;

        loginButton.disabled = true;
        loginButton.textContent = "Logging in...";

        // Clear any previous session before attempting a new login
        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");

        try {
            const response = await fetch(`${API_BASE_URL}/login`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    email,
                    password
                })
            });

            const contentType = response.headers.get("content-type") || "";

            if (!contentType.includes("application/json")) {
                throw new Error("Invalid server response.");
            }

            const data = await response.json();

            if (!response.ok) {
                message.textContent =
                    typeof data.detail === "string"
                        ? data.detail
                        : "Login failed.";

                message.style.color = "#dc2626";
                message.style.display = "block";
                return;
            }

            // Validate login response
            if (
                !data.access_token ||
                typeof data.access_token !== "string" ||
                !["admin", "contractor"].includes(data.role)
            ) {
                throw new Error("Invalid login response from server.");
            }

            // Store JWT for the current tab session
            sessionStorage.setItem("access_token", data.access_token);
            sessionStorage.setItem("user_role", data.role);

            // Redirect according to role
            if (data.role === "admin") {
                window.location.replace("index.html");
            } else {
                window.location.replace("contractor-dashboard.html");
            }

        } catch (error) {
            sessionStorage.removeItem("access_token");
            sessionStorage.removeItem("user_role");

            message.textContent =
                error.message === "Failed to fetch"
                    ? "Unable to connect to the server. Please try again."
                    : "Login failed due to an unexpected server response.";

            message.style.color = "#dc2626";
            message.style.display = "block";

            console.error("Login error:", error);

        } finally {
            loginButton.disabled = false;
            loginButton.textContent = "Login";
        }
    });
}


// Logout handling
function logout() {
    sessionStorage.removeItem("access_token");
    sessionStorage.removeItem("user_role");

    window.location.replace("login.html");
}
