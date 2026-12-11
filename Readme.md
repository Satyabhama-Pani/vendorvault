# VendorVault – Contractor & Document Management System

VendorVault is a web-based application designed to manage contractor information and their associated documents. It provides a centralized platform to organize contractor records, upload and download documents, and manage document expiry dates.

**Project Status:** In Progress

## Technologies Used

- **Programming Language:** Python
- **Backend Framework:** FastAPI
- **ORM:** SQLAlchemy
- **Database:** SQLite
- **Frontend:** HTML, CSS, JavaScript

## Features

- Contractor information management.
- Add and manage contractor records.
- PDF document upload functionality.
- Download uploaded documents.
- Document expiry-date management.
- Update document expiry dates.
- REST API development using FastAPI.
- Database integration using SQLAlchemy.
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
├── .gitignore
├── requirement.txt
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
pip install -r requirement.txt
```

### 5. Run the application

```bash
uvicorn app.main:app --reload
```

### 6. Access API Documentation

Open the following URL in your browser:

```text
http://127.0.0.1:8000/docs
```

## Learning Outcomes

- Understanding backend development with FastAPI.
- Building REST APIs.
- Working with databases using SQLAlchemy.
- Performing database operations with SQLite.
- Handling PDF file uploads and downloads.
- Connecting frontend JavaScript with backend APIs.
- Managing document expiry dates.

## Future Improvements

- Improve input validation and error handling.
- Enhance application security.
- Add more contractor and document management capabilities.
- Improve application testing and reliability.

---

**Note:** VendorVault is currently under development. Additional features and improvements are planned.