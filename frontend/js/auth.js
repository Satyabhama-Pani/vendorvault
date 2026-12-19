
const API_BASE_URL = window.API_BASE_URL;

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

        message.hidden = true;
        emailInput.removeAttribute("aria-invalid");
        passwordInput.removeAttribute("aria-invalid");

        // Prevent duplicate submissions
        if (loginButton.disabled) return;

        loginButton.disabled = true;
        loginButton.textContent = "Logging in...";
        // Render free instances sleep when idle; warn instead of
        // leaving the user staring at a frozen-looking button.
        const wakeTimer = window.setTimeout(() => {
            if (loginButton.disabled) {
                loginButton.textContent =
                    "Server is waking up, first sign-in may take a few seconds";
            }
        }, 3000);

        // Clear previous session
        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");
        sessionStorage.removeItem("registration_status_token");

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

                message.hidden = false;
                passwordInput.setAttribute("aria-invalid", "true");
                passwordInput.focus();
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

            // Store JWT for current tab session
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
            sessionStorage.removeItem("registration_status_token");

            message.textContent =
                error.message === "Failed to fetch"
                    ? "Unable to connect to the server. Please try again."
                    : "Login failed due to an unexpected server response.";

            message.hidden = false;

            console.error("Login error:", error);

        } finally {
            window.clearTimeout(wakeTimer);
            loginButton.disabled = false;
            loginButton.textContent = "Sign in";
        }
    });
}

// Logout handling
function logout() {
    sessionStorage.removeItem("access_token");
    sessionStorage.removeItem("user_role");
    sessionStorage.removeItem("registration_status_token");

    window.location.replace("login.html");
}
