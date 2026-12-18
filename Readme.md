# 🗂️ VendorVault – Contractor & Document Management System

VendorVault is a web-based contractor document management system designed to organize contractor information and manage their associated documents through a centralized platform.

It helps administrators manage contractor accounts, review registrations, maintain document records, monitor expiry dates, and manage document-related notifications. Contractors can access their own dashboard and manage their documents through a separate interface.

**🚀 Project Status:** Deployed — frontend on Netlify, backend on Render, database & file storage on Supabase

---

## 📌 1. Problem Statement

Managing contractor information and important documents manually can become difficult as the number of contractors increases.

Documents may be scattered across different locations, expiry dates can be overlooked, and administrators may find it difficult to track contractor records efficiently.

VendorVault addresses these problems by providing a centralized platform for contractor management and document tracking.

## 📖 2. Project Overview

VendorVault provides two separate interfaces:

- **Admin Panel:** Allows administrators to manage contractors, review registrations, manage documents, and monitor notifications.
- **Contractor Panel:** Allows approved contractors to access their dashboard, view their profile, and manage their own documents.

The application uses a FastAPI backend, a relational database, and a JavaScript-based frontend.

## ✨ 3. Key Features

### 🔐 Authentication and Account Management
- User registration and login.
- JWT-based authentication.
- Role-based access for administrators and contractors.
- Pending contractor registration approval.
- Registration status tracking.
- Separate admin and contractor interfaces.

### 👥 Contractor Management
- Add and manage contractor records.
- View registered contractors.
- Approve or reject contractor registrations.
- Delete contractor records and their associated database records.

### 📄 Document Management
- Upload PDF documents.
- Validate PDF file format and file size.
- Download uploaded documents.
- Manage document information and expiry dates.
- Restrict contractors to accessing their own documents.

### ⏰ Expiry Management and Notifications
- Track document expiry dates.
- Identify valid, expiring, and expired documents.
- Generate expiry reminder notifications.
- View in-app notifications.

### 📊 Dashboard
- Admin dashboard with contractor and document statistics.
- Separate contractor dashboard.
- Organized contractor and document information.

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
- `security.py` – Authentication and token-related functionality.
- `alembic/` – Database migration management.

## 📁 6. Project Structure

```text
vendorvault/
│
├── app/
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   └── security.py
│
├── alembic/
│   └── versions/
│
├── frontend/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   ├── index.html
│   ├── contractors.html
│   ├── documents.html
│   ├── register.html
│   └── pending.html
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
├── .gitignore
├── alembic.ini
├── requirements.txt
└── README.md
```

*Note: This structure highlights the main project components. Additional frontend files and backend modules may exist.*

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
.venv\Scripts\activate
```

### Step 4: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 5: Configure Environment Variables

Create a `.env` file in the project root and configure the required variables:

```env
DATABASE_URL=your_database_connection_string
SECRET_KEY=a_long_random_string_at_least_32_characters
SUPABASE_URL=your_supabase_project_url
SUPABASE_SECRET_KEY=your_supabase_secret_key
FRONTEND_ORIGINS=http://127.0.0.1:5500,http://localhost:5500
```

See `.env.example`. `SECRET_KEY` is required — the backend refuses to
start without it. The frontend automatically uses a local backend
(`http://127.0.0.1:8000`) when served from localhost, and the deployed
Render API otherwise (see `frontend/js/config.js`).

Use your own Supabase credentials. Never upload `.env` or secret keys to GitHub.

### Step 6: Apply Database Migrations

```bash
alembic upgrade head
```

### Step 7: Start the Backend Server

```bash
uvicorn app.main:app --reload
```

### Step 8: Start the Frontend

Open another terminal from the project root:

```bash
python -m http.server 5500 --directory frontend
```

Open the application:

```text
http://127.0.0.1:5500
```

### Step 9: Access API Documentation

API docs are disabled by default (they list every endpoint publicly).
For local development, set `ENABLE_API_DOCS=1` in `.env`, restart the
backend, then open:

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
4. Approved contractors can log in and access their dashboard.
5. Contractors can manage their own document records.
6. Administrators can manage contractor and document information.
7. The system tracks document expiry dates and supports in-app reminder notifications.

## 🎯 10. Project Objectives

- Build a practical backend application using FastAPI.
- Understand REST API development and integration.
- Implement authentication and role-based authorization.
- Work with relational databases using SQLAlchemy.
- Manage database schema changes using Alembic.
- Implement PDF upload and download functionality.
- Integrate cloud database and file storage services.
- Develop a functional frontend using HTML, CSS, and JavaScript.

## 🚀 11. Deployment (Netlify + Render + Supabase)

| Piece | Service | Notes |
|---|---|---|
| Frontend (`frontend/`) | Netlify — https://vendorvault-app.netlify.app | Publish directory: `frontend`. No build command. `frontend/_headers` adds security + caching headers automatically. |
| Backend (`app/`) | Render (Web Service) — https://vendorvault-api.onrender.com | Build: `pip install -r requirements.txt` · Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT` · Health check path: `/health` |
| Database + PDF storage | Supabase | PostgreSQL via `DATABASE_URL`; private Storage bucket named `uploads`. |

Render environment variables (names only): `DATABASE_URL`, `SECRET_KEY`,
`SUPABASE_URL`, `SUPABASE_SECRET_KEY`, and `FRONTEND_ORIGINS` set to
exactly `https://vendorvault-app.netlify.app` (no trailing slash;
comma-separate multiple origins; `*` is rejected).
If the Render URL changes, update `PRODUCTION_API_BASE_URL` in
`frontend/js/config.js` and redeploy the frontend.
Run `alembic upgrade head` against the Supabase database when models change
(the `b7c4d9a21f03` migration only adds query indexes — safe to run once,
before or after deploying the backend).

### Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests/ -q
```

Tests use a throwaway SQLite database and need no Supabase credentials.

## 🔮 12. Future Improvements

- Add automated email notifications.
- Expand automated test coverage.
- Add additional reporting and document management capabilities.
- Improve backup and recovery procedures.

## 👨‍💻 13. Developer
**Name:** Satyabhama Pani

**GitHub:** [Satyabhama-Pani](https://github.com/Satyabhama-Pani)

**LinkedIn:** [Satyabhama Pani](https://www.linkedin.com/in/satyabhamapani06/)

---

## 📌 Project Status

The core application features have been implemented, including authentication, contractor registration approval, contractor management, document management, expiry tracking, and in-app notifications.

The application is deployed: frontend on Netlify, backend on Render,
and database/file storage on Supabase.

---

**Disclaimer:** VendorVault is a document-management tool. It does not independently verify document authenticity, legal validity, or regulatory compliance.