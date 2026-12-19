# 🗂️ VendorVault – Contractor & Document Management System

VendorVault is a web-based contractor document management system designed to organize contractor information and manage their associated documents through a centralized platform.

It helps administrators manage contractor accounts, review registrations, maintain document records, monitor expiry dates, and manage document-related notifications. Contractors can access their own dashboard and manage their documents through a separate interface.

**🚀 Project Status:** Deployed – Frontend on Cloudflare Pages, Backend on Render, Database and File Storage on Supabase

- **Live App:** https://vendorvault-app.pages.dev
- **Backend API:** https://vendorvault-api.onrender.com

---

## 📌 1. Problem Statement

Managing contractor information and important documents manually can become difficult as the number of contractors increases.

Documents may be scattered across folders, chats, and email, expiry dates can be overlooked, and administrators may find it difficult to track contractor records and approvals efficiently.

VendorVault addresses these problems by providing a centralized platform for contractor management, document tracking, approvals, and expiry reminders.

## 📖 2. Project Overview

VendorVault provides two separate interfaces:

- **Admin Panel:** Allows administrators to manage contractors, review registrations, manage documents, track expiry dates, and monitor notifications.
- **Contractor Panel:** Allows approved contractors to access their dashboard, view their profile, change their password, and manage their own documents.

The application uses a FastAPI backend, a PostgreSQL database, Supabase Storage for PDF files, and a JavaScript-based frontend.

## ✨ 3. Key Features

### 🔐 Authentication and Account Management
- User registration and login.
- JWT-based authentication.
- Role-based access for administrators and contractors.
- Pending contractor registration approval.
- Registration status tracking. The pending page checks the status every 5 seconds and updates by itself after admin approval.
- Separate admin and contractor interfaces.
- Contractors can change their password from their profile after entering the current password.

### 👥 Contractor Management
- Add, edit, search, and manage contractor records.
- View registered contractors.
- Approve or reject contractor registrations.
- Delete contractor records and their associated database records.

### 📄 Document Management
- Upload PDF documents.
- Validate PDF file format and file size.
- Download uploaded documents.
- Manage document information and expiry dates.
- Restrict contractors to accessing only their own documents.

### ⏰ Expiry Management and Notifications
- Track document expiry dates.
- Identify expired, expiring soon, valid, and no-expiry-date documents.
- Automatically generate expiry reminder notifications inside the app.
- View in-app notifications through the notification bell.
- Refresh reminders manually with the Generate Reminders button.
- No email warnings are sent in this version.

### 📊 Dashboard
- Admin dashboard with contractor and document statistics.
- Separate contractor dashboard.
- Organized contractor and document information.
- Slideable sidebar: it collapses to icons on desktop and opens as a drawer on mobile.
- The sign-in page wakes the backend early, so the first login feels faster.

## 🛠️ 4. Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| ORM | SQLAlchemy |
| Database | PostgreSQL (Supabase) |
| Database Migrations | Alembic |
| Authentication | JWT |
| Frontend | HTML, CSS, JavaScript |
| API Communication | JavaScript Fetch API |
| File Storage | Supabase Storage |
| API Documentation | Swagger UI |
| Frontend Hosting | Cloudflare Pages |
| Backend Hosting | Render |
| Automated Tests | Pytest |

## 🏗️ 5. Project Architecture

VendorVault follows a frontend-backend architecture.

```text
                   VendorVault
                        |
             +----------+----------+
             |                     |
          Frontend               Backend
       HTML, CSS, JS              FastAPI
             |                     |
             |                  REST APIs
             |                     |
             +--- HTTP Requests ---+
                                   |
                         +---------+---------+
                         |                   |
                      Database           File Storage
                    PostgreSQL          Supabase Storage
                    (Supabase)          (PDF Documents)
```

### Main Backend Components

- `main.py` – API endpoints and application logic.
- `models.py` – Database models.
- `schemas.py` – Request and response validation.
- `database.py` – Database connection and session management.
- `security.py` – Password hashing and JWT token functionality.
- `create_admin.py` – One-time script to create the admin account.
- `migrations/` – Alembic database migration management.

## 📁 6. Project Structure

```text
vendorvault/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── security.py
│   └── create_admin.py
│
├── frontend/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   ├── login.html
│   ├── register.html
│   ├── pending.html
│   ├── index.html
│   ├── contractors.html
│   ├── documents.html
│   ├── expiry.html
│   ├── contractor-dashboard.html
│   ├── contractor-documents.html
│   ├── contractor-profile.html
│   ├── favicon.svg
│   └── _headers
│
├── migrations/
│   ├── env.py
│   └── versions/
│
├── screenshots/
│   ├── admin_dashboard.png
│   ├── all_contractors.png
│   ├── all_documents.png
│   ├── contractors_dashboard.png
│   ├── expiry_documents.png
│   ├── login_page.png
│   ├── my_profile.png
│   ├── notifications.png
│   └── registration.png
│
├── tests/
│   └── test_api.py
│
├── .gitignore
├── alembic.ini
├── requirements.txt
└── Readme.md
```

## ⚙️ 7. Installation and Setup

### Prerequisites

- Python 3.10 or later.
- Git.
- A Supabase project with PostgreSQL and Storage configured.

### Step 1: Clone the Repository

```bash
git clone https://github.com/Satyabhama-Pani/vendorvault.git
cd vendorvault
```

### Step 2: Create a Virtual Environment

```bash
python -m venv .venv
```

### Step 3: Activate the Virtual Environment

**Windows:**

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

### Step 4: Install Dependencies

```powershell
python -m pip install -r requirements.txt
```

### Step 5: Configure Environment Variables

Create a `.env` file in the project root, beside the `app` and `frontend` folders, and configure the required variables:

```env
DATABASE_URL=your_database_connection_string
SECRET_KEY=your_long_random_secret_key
SUPABASE_URL=your_supabase_project_url
SUPABASE_SECRET_KEY=your_supabase_secret_key
FRONTEND_ORIGINS=http://127.0.0.1:5500,http://localhost:5500
```

Use your own Supabase credentials. Never upload `.env` or secret keys to GitHub.

For production on Render, set `FRONTEND_ORIGINS` to the exact Cloudflare Pages address:

```env
FRONTEND_ORIGINS=https://vendorvault-app.pages.dev
```

Do not use `*` and do not add a trailing slash.

### Step 6: Apply Database Migrations

```powershell
alembic upgrade head
```

### Step 7: Start the Backend Server

```powershell
python -m uvicorn app.main:app --reload --port 8000
```

Check that the backend is running:

```text
http://127.0.0.1:8000/health
```

### Step 8: Start the Frontend

Open another terminal from the project root:

```powershell
cd frontend
python -m http.server 5500
```

Open the application:

```text
http://127.0.0.1:5500/login.html
```

If your `.env` points to Supabase, the local app uses the real database. While testing locally, only view and check login; do not delete or edit real records.

### Step 9: Access API Documentation

API documentation is off by default. For local use, set this in `.env`:

```env
ENABLE_API_DOCS=1
```

Then restart the backend and open:

```text
http://127.0.0.1:8000/docs
```

## 🖼️ 8. Application Screenshots

### 🔑 Authentication

**Login Page**

![VendorVault Login](screenshots/login_page.png)

**New Contractor Registration**

![Contractor Registration](screenshots/registration.png)

### 📊 Admin Panel

**Admin Dashboard**

![Admin Dashboard](screenshots/admin_dashboard.png)

**All Contractors**

![All Contractors](screenshots/all_contractors.png)

**All Documents**

![All Documents](screenshots/all_documents.png)

**Expiry Documents**

![Expiry Documents](screenshots/expiry_documents.png)

**Notifications**

![Notifications](screenshots/notifications.png)

### 👤 Contractor Panel

**Contractor Dashboard**

![Contractor Dashboard](screenshots/contractors_dashboard.png)

**My Profile**

![Contractor Profile](screenshots/my_profile.png)

## 🔄 9. Application Workflow

1. A contractor creates an account through the registration page.
2. The newly registered account remains pending until administrator approval.
3. The administrator reviews the registration and approves or rejects it.
4. The pending page updates by itself after approval.
5. Approved contractors sign in normally and access their dashboard.
6. Contractors can manage only their own document records.
7. Administrators can manage contractor and document information.
8. The system tracks document expiry dates and creates automatic in-app reminder notifications.

## 🎯 10. Project Objectives

- Build a practical backend application using FastAPI.
- Understand REST API development and integration.
- Implement authentication and role-based authorization.
- Work with relational databases using SQLAlchemy.
- Manage database schema changes using Alembic.
- Implement PDF upload and download functionality.
- Integrate cloud database and file storage services.
- Develop a functional frontend using HTML, CSS, and JavaScript.
- Deploy the frontend, backend, database, and file storage using free-tier services.
- Add automated API tests for important application flows.

## 🔮 11. Future Improvements

- Add automated email expiry warnings if a company adopts the project.
- Add proper email-link password reset if a company adopts the project.
- Add additional reporting and document management capabilities.
- Improve backup and recovery procedures.
- Add document preview and bulk actions.

## 👨‍💻 12. Developer
**Name:** Satyabhama Pani

**GitHub:** [Satyabhama-Pani](https://github.com/Satyabhama-Pani)

**LinkedIn:** [Satyabhama Pani](https://www.linkedin.com/in/satyabhamapani06/)

---

## 📌 Project Status

The core application features have been implemented and deployed, including authentication, contractor registration approval, contractor management, document management, expiry tracking, automatic in-app notifications, and change password.

VendorVault is currently a portfolio/demo project. If a company wants to use it in the future, email warnings and proper email-link password reset can be added.

Automated API tests cover sign-in, registration and approval, contractor add/edit/delete, document upload rules, expiry reminders, notifications, and change password:

```powershell
python -m pip install pytest httpx
python -m pytest tests/ -q
```

---

**Disclaimer:** VendorVault is a document-management tool. It does not independently verify document authenticity, legal validity, or regulatory compliance.
