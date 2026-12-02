# Library Management System

A beginner-friendly web-based **Library Management System** built with **Python**, **Django**, **SQLite**, **HTML/CSS**, and **Bootstrap 5**.

## Features

- **Book Management (CRUD)**: Add, view, update, and delete books while tracking total and available quantities.
- **Member Management (CRUD)**: Register, view, update, and delete library members, including active loan counts.
- **Book Search**: Search books by title, author, or ISBN.
- **Issue & Return Workflow**:
  - Issue books to registered members with configurable due dates (defaults to 14 days).
  - Automatically decreases `available_quantity` on issue and increases it on return inside database transactions.
  - Prevents issuing books when `available_quantity` is `0`.
  - Prevents returning the same issue record more than once.
  - Protects against deleting books or members that still have active (`ISSUED`) loans.
- **Issue & Return History**: View all issue/return records with status badges (`Issued`, `Overdue`, `Returned`) and filter by status or text query.
- **Security & Validation**: Server-side form validation, CSRF protection (`{% csrf_token %}`), and `POST`-only endpoints (`@require_POST`) for delete and return actions.

## Tech Stack

- **Backend**: Python 3.12, Django 6.1
- **Database**: SQLite (`db.sqlite3`)
- **Frontend**: Django Templates, Bootstrap 5.3, Bootstrap Icons, custom CSS

## Project Structure

```text
libraary_management/
├── db.sqlite3
├── manage.py
├── requirements.txt
├── library_project/
│   ├── settings.py
│   └── urls.py
└── library/
    ├── admin.py
    ├── forms.py
    ├── models.py
    ├── tests.py
    ├── urls.py
    ├── views.py
    ├── management/
    │   └── commands/
    │       └── seed_library.py
    ├── migrations/
    │   └── 0001_initial.py
    ├── static/
    │   └── library/css/styles.css
    └── templates/
        └── library/
            ├── base.html
            ├── book_form.html
            ├── book_list.html
            ├── dashboard.html
            ├── issue_form.html
            ├── issue_history.html
            ├── member_form.html
            └── member_list.html
```

## Database Models

1. **`Book`** (`library/models.py`)
   - `title`, `author`, `isbn` (unique), `quantity`, `available_quantity`, `created_at`
2. **`Member`** (`library/models.py`)
   - `full_name`, `email` (unique), `phone`, `address`, `joined_at`
3. **`IssueRecord`** (`library/models.py`)
   - `book` (`ForeignKey` → `Book`), `member` (`ForeignKey` → `Member`), `issue_date`, `due_date`, `return_date`, `status` (`ISSUED` / `RETURNED`)

## Setup & Installation

### 1. Create and Activate Virtual Environment (Windows PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

> If PowerShell blocks script execution, run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once, or invoke Python directly with `.\venv\Scripts\python.exe`.

### 2. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 3. Apply Database Migrations

```powershell
python manage.py migrate
```

### 4. (Optional) Seed Sample Data

Populate the database with sample books, members, and issue/return history:

```powershell
python manage.py seed_library
```

### 5. Run the Development Server

```powershell
python manage.py runserver
```

Open `http://127.0.0.1:8000/` in your browser.

## Available Routes

| Route | Purpose |
| --- | --- |
| `/` | Library dashboard & recent activity |
| `/books/` | Book catalog & search (`?q=...`) |
| `/books/add/` | Add a new book |
| `/books/<id>/edit/` | Edit an existing book |
| `/books/<id>/delete/` | Delete a book (`POST` only) |
| `/members/` | Registered members & search (`?q=...`) |
| `/members/add/` | Register a new member |
| `/members/<id>/edit/` | Edit a member |
| `/members/<id>/delete/` | Delete a member (`POST` only) |
| `/issues/` | Issue & return history (`?status=...&q=...`) |
| `/issues/new/` | Issue a book to a member |
| `/issues/<id>/return/` | Record a book return (`POST` only) |
| `/admin/` | Django Admin interface |

## Running Tests

Run the automated test suite:

```powershell
python manage.py test -v 2
```

*(Note: Run `python manage.py createsuperuser` if you want to log in to `/admin/`.)*
