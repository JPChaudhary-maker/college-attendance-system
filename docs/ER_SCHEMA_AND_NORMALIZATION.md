# ER Modeling, Relational Schema & Normalization Verification (`college_attendance_db`)

> **Database:** `college_attendance_db` (MySQL `9.7.1`, `InnoDB`, `utf8mb4_unicode_ci`)  
> **Scope:** Verified directly against the live schema, `information_schema` constraints, and [schema.sql](file:///Users/apple/Desktop/project/college-attendance-system/database/schema.sql).

---

## 1. Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    USERS ||--o| PROFESSORS : "has profile (1:0..1)"
    ACADEMIC_YEARS ||--o{ CLASS_SECTIONS : "contains (1:N)"
    STUDENTS ||--o{ STUDENT_SECTION_ENROLLMENTS : "enrolled via (1:N)"
    CLASS_SECTIONS ||--o{ STUDENT_SECTION_ENROLLMENTS : "assigns (1:N)"
    SUBJECTS ||--o{ SUBJECT_OFFERINGS : "offered in (1:N)"
    PROFESSORS ||--o{ SUBJECT_OFFERINGS : "teaches (1:N)"
    CLASS_SECTIONS ||--o{ SUBJECT_OFFERINGS : "receives (1:N)"
    SUBJECT_OFFERINGS ||--o{ LECTURES : "schedules (1:N)"
    USERS ||--o{ LECTURES : "creates / closes (1:N)"
    LECTURES ||--o{ ATTENDANCE : "records (1:N)"
    STUDENTS ||--o{ ATTENDANCE : "marked in (1:N)"
    USERS ||--o{ ATTENDANCE : "marks (1:N)"
    ATTENDANCE ||--o{ ATTENDANCE_AUDIT : "logged in (1:N)"
    LECTURES ||--o{ ATTENDANCE_AUDIT : "references (1:N)"
    STUDENTS ||--o{ ATTENDANCE_AUDIT : "references (1:N)"
    USERS ||--o{ ATTENDANCE_AUDIT : "changed by (1:N)"

    USERS {
        int user_id PK
        varchar username UK
        varchar email UK
        varchar full_name
        varchar password_hash
        enum role
        tinyint is_active
        datetime last_login_at
    }
    PROFESSORS {
        int professor_id PK
        int user_id FK,UK
        varchar employee_code UK
        varchar full_name
        varchar email UK
        varchar phone
        varchar designation
        varchar department_name
        tinyint is_active
    }
    ACADEMIC_YEARS {
        int academic_year_id PK
        varchar year_label UK
        date start_date
        date end_date
        tinyint is_current
        tinyint is_active
    }
    CLASS_SECTIONS {
        int section_id PK
        int academic_year_id FK
        tinyint semester
        varchar division
        varchar program_name
        tinyint is_active
    }
    STUDENTS {
        int student_id PK
        varchar enrollment_no UK
        varchar full_name
        varchar email UK
        varchar phone
        smallint admission_year
        tinyint is_active
    }
    STUDENT_SECTION_ENROLLMENTS {
        int enrollment_id PK
        int student_id FK
        int section_id FK
        varchar roll_number
        date enrolled_from
        date enrolled_to
        enum enrollment_status
    }
    SUBJECTS {
        int subject_id PK
        varchar subject_code UK
        varchar subject_name
        tinyint semester
        tinyint credits
        enum subject_type
        tinyint is_active
    }
    SUBJECT_OFFERINGS {
        int offering_id PK
        int subject_id FK
        int professor_id FK
        int section_id FK
        tinyint is_active
    }
    LECTURES {
        int lecture_id PK
        int offering_id FK
        int lecture_number
        date lecture_date
        varchar topic
        enum status
        int created_by_user_id FK
        datetime closed_at
        int closed_by_user_id FK
    }
    ATTENDANCE {
        int attendance_id PK
        int lecture_id FK
        int student_id FK
        enum status
        varchar remarks
        int marked_by_user_id FK
        datetime marked_at
    }
    ATTENDANCE_AUDIT {
        int audit_id PK
        int attendance_id FK
        int lecture_id FK
        int student_id FK
        enum action_type
        enum old_status
        enum new_status
        int changed_by_user_id FK
        varchar change_reason
        timestamp changed_at
    }
```

---

## 2. Relational Schema Notation

Primary keys are **bold-underlined** (`<u>attr</u>`), foreign keys carry `[FK -> table(attr)]`, and alternate candidate keys carry `[CK]`.

1. **users**(**<u>user_id</u>**, username `[CK]`, email `[CK]`, full_name, password_hash, role, is_active, last_login_at, created_at, updated_at)
2. **professors**(**<u>professor_id</u>**, user_id `[CK, FK -> users(user_id)]`, employee_code `[CK]`, full_name, email `[CK]`, phone, designation, department_name, is_active, created_at, updated_at)
3. **academic_years**(**<u>academic_year_id</u>**, year_label `[CK]`, start_date, end_date, is_current, is_active, created_at, updated_at)
4. **class_sections**(**<u>section_id</u>**, academic_year_id `[CK1, FK -> academic_years(academic_year_id)]`, semester `[CK1]`, division `[CK1]`, program_name, is_active, created_at, updated_at)  
   *Composite Candidate Key `CK1`: `(academic_year_id, semester, division)`*
5. **students**(**<u>student_id</u>**, enrollment_no `[CK]`, full_name, email `[CK]`, phone, admission_year, is_active, created_at, updated_at)
6. **student_section_enrollments**(**<u>enrollment_id</u>**, student_id `[CK1, FK -> students(student_id)]`, section_id `[CK1, FK -> class_sections(section_id)]`, roll_number, enrolled_from `[CK1]`, enrolled_to, enrollment_status, created_at, updated_at)  
   *Composite Candidate Key `CK1`: `(student_id, section_id, enrolled_from)`*
7. **subjects**(**<u>subject_id</u>**, subject_code `[CK]`, subject_name, semester, credits, subject_type, is_active, created_at, updated_at)
8. **subject_offerings**(**<u>offering_id</u>**, subject_id `[CK1, FK -> subjects(subject_id)]`, professor_id `[FK -> professors(professor_id)]`, section_id `[CK1, FK -> class_sections(section_id)]`, is_active, created_at, updated_at)  
   *Composite Candidate Key `CK1`: `(subject_id, section_id)`*
9. **lectures**(**<u>lecture_id</u>**, offering_id `[CK1, FK -> subject_offerings(offering_id)]`, lecture_number `[CK1]`, lecture_date, topic, status, created_by_user_id `[FK -> users(user_id)]`, closed_at, closed_by_user_id `[FK -> users(user_id)]`, created_at, updated_at)  
   *Composite Candidate Key `CK1`: `(offering_id, lecture_number)`*
10. **attendance**(**<u>attendance_id</u>**, lecture_id `[CK1, FK -> lectures(lecture_id)]`, student_id `[CK1, FK -> students(student_id)]`, status, remarks, marked_by_user_id `[FK -> users(user_id)]`, marked_at, updated_at)  
    *Composite Candidate Key `CK1`: `(lecture_id, student_id)` — guarantees one attendance mark per student per lecture.*
11. **attendance_audit**(**<u>audit_id</u>**, attendance_id `[FK -> attendance(attendance_id)]`, lecture_id `[FK -> lectures(lecture_id)]`, student_id `[FK -> students(student_id)]`, action_type, old_status, new_status, changed_by_user_id `[FK -> users(user_id)]`, change_reason, changed_at)

### Referential Integrity Summary
All **17 foreign keys** use `ON UPDATE CASCADE ON DELETE RESTRICT`:
- Parent primary key updates cascade safely to child rows.
- Deleting any parent record (`user`, `professor`, `academic_year`, `class_section`, `student`, `subject`, `subject_offering`, `lecture`, `attendance`) that has dependent history is **strictly blocked** by InnoDB (`ON DELETE RESTRICT`), preventing orphaned attendance or audit records.

---

## 3. Normalization Verification (1NF, 2NF, 3NF)

Every table in `college_attendance_db` was inspected column-by-column against actual functional dependencies rather than assuming textbook compliance.

### 3.1 First Normal Form (1NF) — Satisfied by All 11 Tables
- Every column stores **atomic scalar values** (no comma-separated subject lists, no repeating student-mark columns, no multi-valued phone/email arrays).
- Each table has a well-defined `PRIMARY KEY` (`AUTO_INCREMENT` surrogate PK + natural unique keys).
- Order of rows/columns carries no semantic meaning.
- *Example:* Instead of storing multiple attendance dates inside a `students` row or repeating `student_1, student_2, ...` columns in `lectures`, attendance marks are normalized into atomic rows in `attendance(lecture_id, student_id, status)`.

### 3.2 Second Normal Form (2NF) — Satisfied by All 11 Tables
- **Rule:** Relation must be in 1NF and every non-prime attribute must be **fully functionally dependent** on the whole candidate key (no **partial dependency** on a proper subset of a composite key).
- Single-attribute PK tables (`users`, `professors`, `academic_years`, `students`, `subjects`) cannot have partial dependencies on their single-column PK (and every alternate key is also single-column).
- Junction/composite-key tables (`class_sections`, `student_section_enrollments`, `subject_offerings`, `lectures`, `attendance`):
  - `class_sections`: PK is `section_id`; composite CK is `(academic_year_id, semester, division)`. `program_name` and `is_active` depend on the full section `(academic_year_id, semester, division)`, not on `semester` or `academic_year_id` alone.
  - `student_section_enrollments`: PK is `enrollment_id`; composite CK is `(student_id, section_id, enrolled_from)`. `roll_number`, `enrolled_to`, and `enrollment_status` depend on that specific student-section enrollment period, not solely on `student_id` or `section_id`. (Student name/email stay in `students`; academic year/semester stay in `class_sections`.)
  - `subject_offerings`: Composite CK `(subject_id, section_id)` determines `professor_id` and `is_active`; subject metadata stays in `subjects`, professor metadata stays in `professors`.
  - `lectures`: Composite CK `(offering_id, lecture_number)` determines `lecture_date`, `topic`, `status`, `created_by_user_id`, `closed_at`, `closed_by_user_id`.
  - `attendance`: Composite CK `(lecture_id, student_id)` determines `status`, `remarks`, `marked_by_user_id`, `marked_at` — none depend only on `lecture_id` or only on `student_id`.

### 3.3 Third Normal Form (3NF) & Honest Redundancy Findings
- **Rule:** Relation must be in 2NF with **no transitive dependency** of a non-prime attribute on a candidate key through a non-prime attribute ($X \to Y \to Z$, where $Y$ is not a superkey and $Z$ is non-prime).
- **Verified 3NF (9 of 11 tables cleanly satisfy 3NF):**
  - `users`, `academic_years`, `class_sections`, `students`, `student_section_enrollments`, `subjects`, `subject_offerings`, `lectures`, `attendance`.
  - *Why separated:*
    - `academic_years` is separated from `class_sections` so `start_date`, `end_date`, and `is_current` do not repeat across every division (`year_label` would otherwise cause transitive dependency `section_id -> academic_year_id -> start_date, end_date`).
    - `subjects` is separated from `subject_offerings` so `subject_name`, `credits`, and `subject_type` do not repeat across sections/years.
    - `students` is separated from `student_section_enrollments` so student contact attributes (`full_name`, `email`, `phone`, `admission_year`) do not repeat across semesters or section transfers.
    - `subject_offerings` is separated from `lectures` so `(subject_id, professor_id, section_id)` are not repeated in every lecture row.
- **Honest Findings on Existing / Intentional Denormalization (2 Tables):**
  1. **`professors` (`full_name`, `email`, `is_active` mirrored from `users`):**
     - `user_id` is a `UNIQUE` FK (`users(user_id)`), meaning `user_id` is a **Candidate Key** of `professors`, so intra-table `professor_id -> user_id -> {full_name, email, is_active}` technically does not violate intra-table 3NF because `user_id` is a candidate key. However, **across tables** (`users` $\bowtie$ `professors`), storing `full_name`, `email`, and `is_active` in both `users` and `professors` creates **controlled cross-table redundancy** (potential update anomaly if one table is modified directly via raw SQL without updating the other).
     - *Mitigation:* FastAPI (`admin_service.py`) updates both tables atomically in one transaction, and database integrity checks in the Database Console actively detect any drift (`professor_user_email_mismatch`).
  2. **`attendance_audit` (`lecture_id`, `student_id` stored alongside `attendance_id`):**
     - Since `attendance_id -> (lecture_id, student_id)` in `attendance`, storing `lecture_id` and `student_id` directly inside `attendance_audit` introduces a **cross-table transitive dependency** (`audit_id -> attendance_id -> lecture_id, student_id`).
     - *Why intentional:* This is a deliberate **audit-log denormalization** so `idx_audit_lecture_student(lecture_id, student_id)` can retrieve a lecture's or student's full audit history directly from `attendance_audit` in one indexed scan while enforcing immutable append-only logging (`ON DELETE RESTRICT` + triggers).
