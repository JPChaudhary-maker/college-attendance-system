-- College Student Attendance Management System
-- MySQL 8+ Database Schema: college_attendance_db

CREATE DATABASE IF NOT EXISTS college_attendance_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE college_attendance_db;

-- 1. users
CREATE TABLE IF NOT EXISTS users (
  user_id INT NOT NULL AUTO_INCREMENT,
  username VARCHAR(50) NOT NULL,
  email VARCHAR(120) NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('ADMIN', 'PROFESSOR') NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  last_login_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id),
  UNIQUE KEY uq_users_username (username),
  UNIQUE KEY uq_users_email (email),
  KEY idx_users_role_active (role, is_active)
) ENGINE=InnoDB;

-- 2. professors
CREATE TABLE IF NOT EXISTS professors (
  professor_id INT NOT NULL AUTO_INCREMENT,
  user_id INT NOT NULL,
  employee_code VARCHAR(30) NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(120) NOT NULL,
  phone VARCHAR(20) NULL,
  designation VARCHAR(80) NOT NULL DEFAULT 'Assistant Professor',
  department_name VARCHAR(100) NOT NULL DEFAULT 'Computer Science & Engineering',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (professor_id),
  UNIQUE KEY uq_professors_user_id (user_id),
  UNIQUE KEY uq_professors_employee_code (employee_code),
  UNIQUE KEY uq_professors_email (email),
  KEY idx_professors_active (is_active),
  CONSTRAINT fk_professors_user
    FOREIGN KEY (user_id) REFERENCES users (user_id)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 3. academic_years
CREATE TABLE IF NOT EXISTS academic_years (
  academic_year_id INT NOT NULL AUTO_INCREMENT,
  year_label VARCHAR(20) NOT NULL,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  is_current TINYINT(1) NOT NULL DEFAULT 0,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (academic_year_id),
  UNIQUE KEY uq_academic_years_label (year_label),
  CONSTRAINT chk_academic_years_dates CHECK (end_date > start_date)
) ENGINE=InnoDB;

-- 4. class_sections (Semesters & Divisions per Academic Year)
CREATE TABLE IF NOT EXISTS class_sections (
  section_id INT NOT NULL AUTO_INCREMENT,
  academic_year_id INT NOT NULL,
  semester TINYINT UNSIGNED NOT NULL,
  division VARCHAR(10) NOT NULL,
  program_name VARCHAR(100) NOT NULL DEFAULT 'B.Tech Computer Science & Engineering',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (section_id),
  UNIQUE KEY uq_section_year_sem_div (academic_year_id, semester, division),
  KEY idx_sections_sem_div (semester, division),
  CONSTRAINT chk_sections_semester CHECK (semester BETWEEN 1 AND 8),
  CONSTRAINT fk_sections_academic_year
    FOREIGN KEY (academic_year_id) REFERENCES academic_years (academic_year_id)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 5. students
CREATE TABLE IF NOT EXISTS students (
  student_id INT NOT NULL AUTO_INCREMENT,
  enrollment_no VARCHAR(40) NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(120) NOT NULL,
  phone VARCHAR(20) NULL,
  admission_year SMALLINT UNSIGNED NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (student_id),
  UNIQUE KEY uq_students_enrollment_no (enrollment_no),
  UNIQUE KEY uq_students_email (email),
  KEY idx_students_active (is_active)
) ENGINE=InnoDB;

-- 6. student_section_enrollments (historical enrollment dates supported)
CREATE TABLE IF NOT EXISTS student_section_enrollments (
  enrollment_id INT NOT NULL AUTO_INCREMENT,
  student_id INT NOT NULL,
  section_id INT NOT NULL,
  roll_number VARCHAR(20) NULL,
  enrolled_from DATE NOT NULL,
  enrolled_to DATE NULL,
  enrollment_status ENUM('ACTIVE', 'TRANSFERRED', 'COMPLETED', 'DROPPED') NOT NULL DEFAULT 'ACTIVE',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (enrollment_id),
  UNIQUE KEY uq_student_section_from (student_id, section_id, enrolled_from),
  KEY idx_enrollments_section_dates (section_id, enrolled_from, enrolled_to, enrollment_status),
  KEY idx_enrollments_student (student_id),
  CONSTRAINT chk_enrollment_dates CHECK (enrolled_to IS NULL OR enrolled_to >= enrolled_from),
  CONSTRAINT fk_enrollments_student
    FOREIGN KEY (student_id) REFERENCES students (student_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_enrollments_section
    FOREIGN KEY (section_id) REFERENCES class_sections (section_id)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 7. subjects
CREATE TABLE IF NOT EXISTS subjects (
  subject_id INT NOT NULL AUTO_INCREMENT,
  subject_code VARCHAR(20) NOT NULL,
  subject_name VARCHAR(120) NOT NULL,
  semester TINYINT UNSIGNED NOT NULL,
  credits TINYINT UNSIGNED NOT NULL DEFAULT 4,
  subject_type ENUM('THEORY', 'LAB', 'ELECTIVE') NOT NULL DEFAULT 'THEORY',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (subject_id),
  UNIQUE KEY uq_subjects_code (subject_code),
  KEY idx_subjects_semester (semester, is_active),
  CONSTRAINT chk_subjects_semester CHECK (semester BETWEEN 1 AND 8)
) ENGINE=InnoDB;

-- 8. subject_offerings (Subject + Professor + Class Section assignment)
CREATE TABLE IF NOT EXISTS subject_offerings (
  offering_id INT NOT NULL AUTO_INCREMENT,
  subject_id INT NOT NULL,
  professor_id INT NOT NULL,
  section_id INT NOT NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (offering_id),
  UNIQUE KEY uq_offering_subject_section (subject_id, section_id),
  KEY idx_offerings_professor (professor_id, is_active),
  KEY idx_offerings_section (section_id),
  CONSTRAINT fk_offerings_subject
    FOREIGN KEY (subject_id) REFERENCES subjects (subject_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_offerings_professor
    FOREIGN KEY (professor_id) REFERENCES professors (professor_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_offerings_section
    FOREIGN KEY (section_id) REFERENCES class_sections (section_id)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 9. lectures
CREATE TABLE IF NOT EXISTS lectures (
  lecture_id INT NOT NULL AUTO_INCREMENT,
  offering_id INT NOT NULL,
  lecture_number INT UNSIGNED NOT NULL,
  lecture_date DATE NOT NULL,
  topic VARCHAR(200) NOT NULL,
  status ENUM('OPEN', 'CLOSED') NOT NULL DEFAULT 'OPEN',
  created_by_user_id INT NOT NULL,
  closed_at DATETIME NULL,
  closed_by_user_id INT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (lecture_id),
  UNIQUE KEY uq_lecture_offering_number (offering_id, lecture_number),
  KEY idx_lectures_date_status (lecture_date, status),
  KEY idx_lectures_offering_status_date (offering_id, status, lecture_date),
  CONSTRAINT fk_lectures_offering
    FOREIGN KEY (offering_id) REFERENCES subject_offerings (offering_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_lectures_created_by
    FOREIGN KEY (created_by_user_id) REFERENCES users (user_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_lectures_closed_by
    FOREIGN KEY (closed_by_user_id) REFERENCES users (user_id)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 10. attendance
CREATE TABLE IF NOT EXISTS attendance (
  attendance_id INT NOT NULL AUTO_INCREMENT,
  lecture_id INT NOT NULL,
  student_id INT NOT NULL,
  status ENUM('PRESENT', 'ABSENT') NOT NULL,
  remarks VARCHAR(255) NULL,
  marked_by_user_id INT NOT NULL,
  marked_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (attendance_id),
  UNIQUE KEY uq_attendance_lecture_student (lecture_id, student_id),
  KEY idx_attendance_student_status (student_id, status),
  KEY idx_attendance_lecture_status (lecture_id, status),
  CONSTRAINT fk_attendance_lecture
    FOREIGN KEY (lecture_id) REFERENCES lectures (lecture_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_attendance_student
    FOREIGN KEY (student_id) REFERENCES students (student_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_attendance_marked_by
    FOREIGN KEY (marked_by_user_id) REFERENCES users (user_id)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 11. attendance_audit
CREATE TABLE IF NOT EXISTS attendance_audit (
  audit_id INT NOT NULL AUTO_INCREMENT,
  attendance_id INT NOT NULL,
  lecture_id INT NOT NULL,
  student_id INT NOT NULL,
  action_type ENUM('INSERT', 'UPDATE') NOT NULL,
  old_status ENUM('PRESENT', 'ABSENT') NULL,
  new_status ENUM('PRESENT', 'ABSENT') NOT NULL,
  changed_by_user_id INT NOT NULL,
  change_reason VARCHAR(255) NULL,
  changed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (audit_id),
  KEY idx_audit_attendance (attendance_id),
  KEY idx_audit_lecture_student (lecture_id, student_id),
  KEY idx_audit_changed_at (changed_at, action_type),
  CONSTRAINT fk_audit_attendance
    FOREIGN KEY (attendance_id) REFERENCES attendance (attendance_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_audit_lecture
    FOREIGN KEY (lecture_id) REFERENCES lectures (lecture_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_audit_student
    FOREIGN KEY (student_id) REFERENCES students (student_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_audit_changed_by
    FOREIGN KEY (changed_by_user_id) REFERENCES users (user_id)
    ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;
