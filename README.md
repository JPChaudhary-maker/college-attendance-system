# College Student Attendance Management System

A full-stack web application for managing academic records and manually recording student lecture attendance within a department.

## Tech Stack

- **Frontend:** React.js, Vite, React Router, Axios, CSS, Recharts
- **Backend:** Python, FastAPI, SQLAlchemy, Pydantic, `mysql-connector-python`, JWT (`PyJWT`), `bcrypt`
- **Database:** MySQL 8 (`college_attendance_db`)

## Project Structure

```text
college-attendance-system/
├── frontend/
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── layouts/
│       ├── services/
│       ├── context/
│       └── assets/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   ├── models/
│   │   ├── routers/
│   │   ├── schemas/
│   │   └── services/
│   ├── .env.example
│   └── requirements.txt
├── database/
├── .gitignore
└── README.md
```

## Setup (In Progress)

1. Configure `backend/.env` from `backend/.env.example` with your MySQL 8 credentials for `college_attendance_db`.
2. Inspect the existing MySQL schema before running backend integration.
3. Install backend dependencies in `backend/.venv` and frontend dependencies in `frontend/`.
