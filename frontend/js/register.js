
const API_BASE_URL = window.API_BASE_URL;

const registerForm = document.getElementById("registerForm");

if (registerForm) {
    registerForm.addEventListener("submit", async function (event) {
        event.preventDefault();

        const name = document.getElementById("name").value.trim();
        const email = document.getElementById("email").value.trim().toLowerCase();
        const phone = document.getElementById("phone").value.trim();
        const company_name = document.getElementById("company_name").value.trim();
        const service_type = document.getElementById("service_type").value.trim();
        const password = document.getElementById("password").value;
        const confirmPassword = document.getElementById("confirm_password").value;

        const button = registerForm.querySelector("button[type='submit']");
        const message = document.getElementById("registerMessage");

        function showError(text, fieldId) {
            if (message) {
                message.textContent = text;
                message.hidden = false;
            }
            const field = fieldId && document.getElementById(fieldId);
            if (field) {
                field.setAttribute("aria-invalid", "true");
                field.focus();
            }
        }
        registerForm.querySelectorAll("[aria-invalid]")
            .forEach(field => field.removeAttribute("aria-invalid"));
        if (message) message.hidden = true;

        if (password !== confirmPassword) {
            showError("Passwords do not match. Please re-enter them.", "confirm_password");
            return;
        }

        if (!/^[0-9]{10,15}$/.test(phone)) {
            showError("Phone number must contain 10 to 15 digits, with no spaces.", "phone");
            return;
        }

        if (button.disabled) return;

        button.disabled = true;
        button.textContent = "Creating Account...";
        const wakeTimer = window.setTimeout(() => {
            if (button.disabled) {
                button.textContent = "Server is waking up, first sign-in may take a few seconds";
            }
        }, 3000);

        // A new registration replaces any session in this tab.
        sessionStorage.removeItem("access_token");
        sessionStorage.removeItem("user_role");

        try {
            const response = await fetch(`${API_BASE_URL}/register`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    name,
                    email,
                    phone,
                    company_name: company_name || null,
                    service_type,
                    password
                })
            });

            const data = await response.json();

            if (!response.ok) {
                const detail = typeof data.detail === "string"
                    ? data.detail
                    : "Registration failed. Please check your details.";

                showError(detail);
                return;
            }

            if (data.status === "pending" && data.status_token) {
                sessionStorage.setItem("registration_status_token", data.status_token);
                window.location.replace("pending.html");
            } else {
                showError("Unexpected registration response. Please try signing in.");
            }

        } catch (error) {
            console.error("Registration error:", error);
            showError("Unable to connect to the server. Please try again.");

        } finally {
            window.clearTimeout(wakeTimer);
            button.disabled = false;
            button.textContent = "Create Account";
        }
    });
}
