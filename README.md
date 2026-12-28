# Lost and Found Portal

A web application built with Flask and MySQL for reporting lost and found items, submitting ownership claims, proposing matches for lost items and managing removal requests. Users sign in through the shared sign-in form; administrators use the same form and the separate admin dashboard.

## Contents

- [Overview](#overview)
- [Features](#features)
- [Technology stack](#technology-stack)
- [Project structure](#project-structure)
- [Installation](#installation)
- [Database setup](#database-setup)
- [Running the application](#running-the-application)
- [Application workflows](#application-workflows)
- [Routes](#routes)
- [Security](#security)
- [Screenshots](#screenshots)
- [Future improvements](#future-improvements)
- [Author](#author)

## Overview

Lost and Found Portal keeps lost and found reports, ownership claims and found-item submissions together. Reports require administrator approval before they are listed publicly to signed-in and unsigned-in visitors.

Objectives:

- Keep lost and found reports in one searchable place.
- Publish only approved, active reports.
- Let users submit ownership evidence for found items.
- Let users report a found item that corresponds to someone else's lost report.
- Let administrators review reports, claims, submissions and removal requests.

## Features

### Users

- Register a regular-user account and sign in or out.
- Report a lost or found item with a name, location, date, contact number, verification description and optional photo.
- Browse approved, active listings, search them and filter by lost or found status.
- Claim an approved, active `found` item with an ownership description up to 500 characters.
- Optionally attach a PNG, JPG/JPEG, GIF, WEBP or PDF proof file up to 8 MB to a claim.
- Submit a found-item match for an approved, active `lost` item, including location, contact number and description.
- Track personal claims, reports and found-item submissions.
- Edit owned reports that are pending or approved and are still active.
- Request removal of an owned active report with a reason up to 2,000 characters.

### Administrators

- Sign in through the same form as regular users.
- Review dashboard totals and search/filter report records.
- Search and filter claims by item or claimant and filter by status.
- Approve or reject item reports.
- Approve or reject ownership claims.
- Open claim proof files through an administrator-only route.
- Approve or reject found-item submissions.
- Approve or reject report removal requests.

## Technology stack

| Technology | Purpose |
|---|---|
| Python 3.10+ | Application language |
| Flask 3.1.3 | Routing, sessions, flash messages and file serving |
| Jinja2 3.1.6 | HTML templates |
| Werkzeug 3.1.8 | Password hashing and filename sanitising |
| python-dotenv 1.2.5 | Loading local database settings from `.env` |
| MySQL | Database storage |
| mysql-connector-python | MySQL database driver |
| HTML and CSS | Browser interface |

`requirements.txt` pins Flask and its supporting packages, Werkzeug, python-dotenv and `mysql-connector-python==9.7.0`. Install every dependency with `pip install -r requirements.txt`.

## Project structure

```text
.
├── app.py              # Flask application, routes, CSRF check and admin guard
├── db.py               # MySQL connection and database operations
├── utility.py          # Sign-in, registration, form validation and uploads
├── requirements.txt    # Pinned Python dependencies
├── .env.example        # Example names for local database settings
├── .gitignore
├── README.md
├── migrations/
│   ├── 20261227_add_report_management_fields.sql
│   └── 20261227_add_removal_request_reason.sql
├── templates/
│   ├── index.html      # Sign-in and registration page
│   ├── home.html       # Listings and user activity
│   └── admin.html      # Administrator dashboard
└── static/
    ├── style.css
    ├── home.css
    ├── admin.css
    └── uploads/        # Public item photos; contents are not committed
```

Runtime claim proofs are stored outside the public `static` directory at `instance/claim_proofs/`. The `instance/` directory is excluded from Git.

## Installation

The commands below are for Windows PowerShell. You need Python 3.10 or later, MySQL Server and Git.

### 1. Clone and enter the project

```powershell
git clone https://github.com/suriya283/Lost-and-Found-Portal.git
cd Lost-and-Found-Portal
```

### 2. Create and activate a virtual environment

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks the activation script, allow it for the current process:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

In Command Prompt, activate the environment with:

```bat
.venv\Scripts\activate.bat
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Database setup

Choose the procedure that matches the installation state:

- **Fresh installation:** create the database and use the complete initial schema in this README. The schema already includes `lifecycle_status`, `duplicate_of_item_id`, `removal_request_status`, and `removal_request_reason`; do not run the migration files for a fresh database.
- **Existing installation:** back up the database, then run the two migration files exactly once and in the order listed below. Do not recreate the tables or rerun migrations after they have been applied.

### 1. Fresh installation: create the database and initial tables

Open MySQL and run the complete SQL schema below. It includes every report-management field used by the current application:

```sql
CREATE DATABASE lost_and_found CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci;
USE lost_and_found;

CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    username VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL
);

CREATE TABLE admin (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE,
    password VARCHAR(255) NOT NULL
);

CREATE TABLE items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    item_name VARCHAR(200) NOT NULL,
    item_description TEXT,
    verification_description TEXT NOT NULL,
    location VARCHAR(400) NOT NULL,
    date DATE NOT NULL,
    image_location VARCHAR(500),
    mobile_number VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL,
    approval_status VARCHAR(20) NOT NULL DEFAULT 'pending',
    lifecycle_status ENUM('active', 'resolved', 'duplicate', 'removed') NOT NULL DEFAULT 'active',
    duplicate_of_item_id INT NULL DEFAULT NULL,
    removal_request_status ENUM('none', 'pending', 'approved', 'rejected') NOT NULL DEFAULT 'none',
    removal_request_reason TEXT NULL DEFAULT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (duplicate_of_item_id) REFERENCES items(id),
    KEY idx_items_duplicate_of_item_id (duplicate_of_item_id)
);

CREATE TABLE claims (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_id INT NOT NULL,
    claimant_id INT NOT NULL,
    proof_description VARCHAR(500) NOT NULL,
    proof_file VARCHAR(255),
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES items(id),
    FOREIGN KEY (claimant_id) REFERENCES users(id)
);

CREATE TABLE founders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_id INT NOT NULL,
    founder_id INT NOT NULL,
    mobile_number VARCHAR(20) NOT NULL,
    location VARCHAR(400) NOT NULL,
    proof_description TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (item_id) REFERENCES items(id),
    FOREIGN KEY (founder_id) REFERENCES users(id)
);
```

### 2. Existing installation: apply migrations exactly once, in this order

Back up the existing database before running the migrations manually. Apply them exactly once, first the report-management migration and then the removal-reason migration. Do not run them for a fresh installation because the complete initial schema already contains these fields:

```powershell
mysql -u <mysql-username> -p lost_and_found < migrations/20261227_add_report_management_fields.sql
mysql -u <mysql-username> -p lost_and_found < migrations/20261227_add_removal_request_reason.sql
```

The first migration, `20261227_add_report_management_fields.sql`, adds:

- `lifecycle_status`: `active`, `resolved`, `duplicate` or `removed`; existing rows are backfilled to `active`.
- `duplicate_of_item_id`: optional foreign key to another item; existing rows remain `NULL`.
- `removal_request_status`: `none`, `pending`, `approved` or `rejected`; existing rows are backfilled to `none`.

This migration retains existing report records and initializes the three new fields for them without deleting or replacing existing report data.

The second migration, `20261227_add_removal_request_reason.sql`, adds `removal_request_reason TEXT NULL`. Existing records retain their report data and receive `NULL` for the new removal reason field.

For a fresh installation, use the complete initial schema above, including lifecycle, duplicate, removal-status and removal-reason columns. Do not rerun either migration against that fresh schema.

### 3. Configure local database credentials

Copy the example file in Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace the placeholder values with your local settings:

```dotenv
DB_HOST=localhost
DB_USER=your_local_mysql_user
DB_PASSWORD=your_local_mysql_password
DB_NAME=lost_and_found
```

- `DB_HOST` is the MySQL host.
- `DB_USER` is the local MySQL account used by the application.
- `DB_PASSWORD` is that account's password.
- `DB_NAME` is the database name.

`.env` is ignored by Git. Never commit real passwords or the generated `.env` file. `.env.example` contains placeholders only.

The connection in `db.py` calls `load_dotenv()` and then requires all four variables; missing variables cause a clear runtime error.

### 4. Create a database user

Optional SQL for a local account:

```sql
CREATE USER 'lostfound'@'localhost' IDENTIFIED BY '<your-local-password>';
GRANT SELECT, INSERT, UPDATE, DELETE ON lost_and_found.* TO 'lostfound'@'localhost';
```

Never paste a real password into this README or into committed files.

### 5. Create the first administrator

There is no administrator registration page. With the virtual environment active, generate a password hash:

```powershell
python -c "from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass()))"
```

Then insert the account through the MySQL client:

```sql
USE lost_and_found;
INSERT INTO admin (username, password) VALUES ('<admin-username>', '<generated-admin-password-hash>');
```

Use an administrator username that is not used by a regular-user account. The sign-in implementation checks the admin table before the users table.

## Running the application

Ensure the project root is the current directory because item uploads use relative paths.

Optionally set a persistent session secret for the current PowerShell session:

```powershell
$env:FLASK_SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"
```

If `FLASK_SECRET_KEY` is absent, `app.py` generates a random key for that process. A fixed secret keeps sessions valid across restarts; do not commit the value. Also keep `.env` local and outside Git.

Create the public upload directory if needed:

```powershell
New-Item -ItemType Directory -Force static\uploads
python app.py
```

Open <http://127.0.0.1:5000>. The built-in server runs in debug mode for local development and is not a production server.

## Application workflows

### Reporting an item

1. A signed-in user submits a lost or found report.
2. The report starts with `approval_status='pending'` and is not publicly listed until approved.
3. An administrator can approve or reject it. The review route accepts only reports still pending.
4. Approved, active reports whose `status` is not claimed and that have no approved/returned/matched found-item submission are shown in listings.

### Claiming a found item

1. A signed-in user submits an ownership description for an approved, active item whose type is `found`.
2. The submission may include one valid proof file. Proof files must be PNG, JPG/JPEG, GIF, WEBP or PDF, have a matching signature, be non-empty and be no larger than 8 MB.
3. The claim starts as `pending`. A user cannot claim their own report or submit a second pending claim for the same item.
4. Several users may have pending claims for one item.
5. If an administrator approves the claim, the claim becomes `approved` and the item becomes `clamied` in one database transaction.
6. Rejection changes only the claim to `rejected`. Other pending claims remain pending unless they are individually reviewed.

### Found-item submissions for lost items

1. A signed-in user submits the location, contact number and description for an approved, active `lost` item reported by someone else.
2. Location is limited to 100 characters, the contact number to 20 and the description to 2,000.
3. The submission starts with `status='reported'`.
4. A user cannot submit again while their latest submission is pending or accepted.
5. An administrator approves it to `matched` or rejects it to `rejected`.
6. A matched submission removes the lost item from normal public listings; the item's own `status` remains `lost`.

### Editing a report

Only the owner can edit an active report with `approval_status` of `pending` or `approved`. The item type cannot be changed here. Editing an approved report returns it to pending approval before it is listed again. Replacement photos must be PNG, JPG/JPEG, GIF or WEBP, have valid signatures and be no larger than 8 MB.

### Reporting and reviewing removal requests

1. The owner of an active report enters a reason up to 2,000 characters.
2. The report receives `removal_request_status='pending'` and stores `removal_request_reason`.
3. If a pending request is approved, `lifecycle_status` becomes `removed` and the row is retained rather than deleted.
4. If rejected, `lifecycle_status` returns to `active`, the status becomes `rejected` and the reason is cleared.
5. The owner may submit another removal request after rejection.

The `duplicate_of_item_id` field and lifecycle values provide report-management data in the schema, but no separate duplicate-marking administrator route is documented or implemented in the current route set.

### Administrator dashboard

The dashboard shows report totals, searchable report and claim lists, pending removal requests and found-item submissions. Filtering is accepted for the listed status values. Report review and claim/founder/removal review routes require an administrator session and validate the requested action.

## Routes

| Route | Methods | Purpose |
|---|---|---|
| `/` | GET | Sign-in page |
| `/signin` | GET, POST | Sign in |
| `/signup` | GET, POST | Register a regular user |
| `/logout` | GET | Clear the session and sign out |
| `/home` | GET | Browse approved listings and view personal activity |
| `/report` | POST | Submit a lost or found report |
| `/claim` | POST | Submit an ownership claim |
| `/founder` | POST | Submit a found-item match for a lost item |
| `/reports/<id>/edit` | POST | Edit an owned active report |
| `/reports/<id>/removal-request` | POST | Request report removal |
| `/admin` | GET | Administrator dashboard |
| `/admin/items/<id>/<action>` | POST | Approve or reject a report |
| `/admin/claims/<id>/<action>` | POST | Approve or reject a claim |
| `/admin/claims/<id>/proof` | GET | Open a claim proof as an administrator |
| `/admin/founders/<id>/<action>` | POST | Approve or reject a found-item submission |
| `/admin/removal-requests/<id>/<action>` | POST | Approve or reject a removal request |

Review actions use `approve` or `reject` as the final `<action>` segment.

## Security

### Implemented protections

- Werkzeug password hashing for regular and administrator passwords.
- Session clearing during sign-in and sign-out.
- Separate administrator session checks on every `/admin` route and proof route.
- CSRF token validation on every `POST` request.
- Parameterised SQL values for user-supplied data.
- Database environment settings rather than credentials stored in `db.py`.
- A 10 MB Flask request-size limit.
- 8 MB limits and extension/signature checks for claim proofs and replacement report photos.
- Random filenames for claim proofs stored below `instance/claim_proofs/` instead of public `static/`.
- Row locks and transactions for claim review, found-item submissions and report editing/removal operations.

### Remaining limitations

This project is suitable for local development and improvement, not unreviewed public deployment.

- Newly submitted report photos are not validated before being saved to `static/uploads/`, so an HTML or other unexpected file could be treated as a public uploaded file.
- Database credentials and secret keys must be kept in local environment configuration; no production secret manager is implemented.
- There is no sign-in or registration rate limiting.
- Registration has no password-complexity or field-length rules. It hashes the supplied password but does not trim or validate the username, name or password fields, and it does not gracefully handle missing form keys. The database function prevents duplicate usernames.
- Secure cookie options and production security headers are not configured.
- Uploaded claim proofs are signature-checked but are not malware-scanned or content-rendered safely in a sandbox.
- Flask's development server is started with debug mode enabled.
- Uploaded/public-file handling and session security need production hardening.

## Screenshots

Screenshots can be added here:

- Home page
- User dashboard
- Lost/found report form
- Administrator dashboard
- Claim review

## Future improvements

- Validate and serve newly uploaded item photos safely.
- Add a complete first-install schema script and migration runner.
- Add pagination and automatic notifications.
- Add rate limiting, stronger registration validation and automated tests.
- Configure secure session cookies and security headers.
- Add malware scanning or a safer object-storage workflow.
- Use a production WSGI server and production deployment settings.

## Author

GitHub: [suriya283](https://github.com/suriya283)
