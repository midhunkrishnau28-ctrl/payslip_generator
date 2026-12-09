# Employee Payslip Generation System

A Django + SQLite + Bootstrap 5 web application to manage employee salary structures and generate monthly leave-adjusted payslips with print-ready A4 formatting and PDF download.

## Features

- **Authentication**: Built-in Django login/logout with `login_required` protection on all application routes.
- **Employee Management (CRUD)**: Create, search/list, view, edit, and delete employee profiles with validation (unique Employee ID, non-negative amounts, percentages between 0 and 100, non-future joining date).
- **Automated Leave-Based Salary Calculation**:
  - Computes HRA, DA, and Other Allowances from Basic Salary.
  - Calculates Gross Salary, calendar Working Days, Per-Day Salary, Loss of Pay (supports half-day decimal leaves), and Earned Gross.
  - Calculates ESI on Earned Gross and PF on leave-adjusted Basic Salary.
  - Rounds all amounts to 2 decimal places using `Decimal`.
- **Duplicate Payslip Guard**: Detects existing payslips for the same `(employee, month, year)` and offers to view or regenerate/overwrite.
- **Print & PDF Export**: Dedicated `@media print` A4 layout using `window.print()`, plus downloadable PDF export via `xhtml2pdf`.
- **Payslip History**: Filter generated payslips by employee, month, and year.

## Setup Instructions

1. **Create and activate a virtual environment**

   ```bash
   python -m venv venv
   # Windows PowerShell:
   .\venv\Scripts\Activate.ps1
   # macOS / Linux:
   source venv/bin/activate
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Create and apply database migrations**

   ```bash
   python manage.py makemigrations
   python manage.py migrate
   ```

4. **Create a superuser for login**

   ```bash
   python manage.py createsuperuser
   ```

5. **(Optional) Seed a sample employee for testing**

   ```bash
   python manage.py seed_sample_data
   ```

   Sample employee created:
   - **Name**: Ananya Sharma
   - **Employee ID**: `EMP001`
   - **Designation**: Senior Software Engineer
   - **Joining Date**: `2023-04-15`
   - **Basic Salary**: `40000.00`
   - **HRA / DA / Other Allowances**: `40%` / `10%` / `15%`
   - **ESI / PF**: `0.75%` / `12%`

6. **Run the development server**

   ```bash
   python manage.py runserver
   ```

   Open `http://127.0.0.1:8000/` in your browser and sign in with your superuser credentials.

## Running Tests

```bash
python manage.py test payroll
```
