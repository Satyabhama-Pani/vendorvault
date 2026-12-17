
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

        if (password !== confirmPassword) {
            alert("Passwords do not match.");
            return;
        }

        if (!/^[0-9]{10,15}$/.test(phone)) {
            alert("Phone number must contain 10 to 15 digits.");
            return;
        }

        if (button.disabled) return;

        button.disabled = true;
        button.textContent = "Creating Account...";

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
                    company_name,
                    service_type,
                    password
                })
            });

            const data = await response.json();

            if (!response.ok) {
                const detail = typeof data.detail === "string"
                    ? data.detail
                    : "Registration failed. Please check your details.";

                alert(detail);
                return;
            }

            if (data.status === "pending" && data.status_token) {
                sessionStorage.setItem("registration_status_token", data.status_token);
                window.location.replace("pending.html");
            } else {
                alert("Unexpected registration response.");
            }

        } catch (error) {
            console.error("Registration error:", error);
            alert("Unable to connect to the server. Please try again.");

        } finally {
            button.disabled = false;
            button.textContent = "Create Account";
        }
    });
}
