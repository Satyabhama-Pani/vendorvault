# VendorVault – Vendor & Document Management System

VendorVault is a web-based application designed to manage vendor information and their associated documents. It provides a centralized way to organize vendor records, upload and download documents, and track document expiry dates.

**Project Status:** In Progress

## Technologies Used

- **Language:** Python
- **Backend:** FastAPI
- **ORM:** SQLAlchemy
- **Database:** SQLite
- **Frontend:** HTML, CSS, JavaScript
- **API Documentation:** Swagger UI

## Features

- Vendor information management.
- Add and manage vendor records.
- Upload PDF documents.
- Download uploaded documents.
- Manage document expiry dates.
- Update document expiry information.
- REST API development using FastAPI.
- Database operations using SQLAlchemy.
- Frontend-backend communication using JavaScript Fetch API.

## Project Structure

```text
VendorVault/
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   └── schemas.py
│
├── frontend/
│   ├── assets/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   │   ├── app.js
│   │   ├── contractors.js
│   │   ├── documents.js
│   │   ├── expiry.js
│   │   └── toast.js
│   ├── contractors.html
│   ├── documents.html
│   ├── expiry.html
│   ├── index.html
│   └── favicon.svg
│
├── uploads/
├── requirements.txt
├── .gitignore
└── vendorvault.db
```

## Installation & Setup

### 1. Clone the repository

```bash
git clone https://github.com/Satyabhama-Pani/vendorvault.git
cd VendorVault
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

### 3. Activate the virtual environment

**Windows:**

```bash
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Start the FastAPI server

```bash
uvicorn app.main:app --reload
```

### 6. Access the application

- **API Documentation:** http://127.0.0.1:8000/docs
- **API Base URL:** http://127.0.0.1:8000

## Learning Outcomes

- Building REST APIs using FastAPI.
- Integrating Python applications with SQLite using SQLAlchemy.
- Implementing CRUD operations.
- Handling PDF document uploads and downloads.
- Managing document expiry dates.
- Connecting frontend JavaScript with backend APIs.

## Future Improvements

- Improve application validation and error handling.
- Enhance application security.
- Add further vendor and document management capabilities.
- Improve testing and application reliability.

---

**Note:** VendorVault is currently under development. More features and improvements are planned.