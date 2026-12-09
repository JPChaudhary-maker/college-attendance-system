-- ============================================================================
-- PHASE 5: Practical SQL Implementation (DDL, DML, DQL, Joins, Subqueries, Aggregates)
-- Database: college_attendance_db (MySQL 9.7.1)
-- Safe Execution: DDL/DML demos operate on an isolated demo table or inside
-- rolled-back transactions so existing production records remain untouched.
-- ============================================================================

USE college_attendance_db;

-- ----------------------------------------------------------------------------
-- 1. DDL (Data Definition Language): CREATE DATABASE, CREATE TABLE, ALTER, DROP
-- ----------------------------------------------------------------------------

-- 1.1 CREATE DATABASE (idempotent verification)
CREATE DATABASE IF NOT EXISTS college_attendance_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- 1.2 CREATE TABLE (isolated demo table for safe DDL/DML demonstration)
DROP TABLE IF EXISTS attendance_policy_thresholds_demo;
CREATE TABLE attendance_policy_thresholds_demo (
  policy_id INT NOT NULL AUTO_INCREMENT,
  academic_year_id INT NOT NULL,
  min_required_pct DECIMAL(5,2) NOT NULL DEFAULT 75.00,
  warning_pct DECIMAL(5,2) NOT NULL DEFAULT 80.00,
  PRIMARY KEY (policy_id),
  CONSTRAINT fk_demo_policy_year
    FOREIGN KEY (academic_year_id) REFERENCES academic_years (academic_year_id)
    ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT chk_demo_pct CHECK (min_required_pct BETWEEN 0 AND 100)
) ENGINE=InnoDB;

-- 1.3 ALTER TABLE (add column, add index, modify column)
ALTER TABLE attendance_policy_thresholds_demo
  ADD COLUMN remarks VARCHAR(150) NULL AFTER warning_pct,
  ADD INDEX idx_demo_policy_year (academic_year_id);

ALTER TABLE attendance_policy_thresholds_demo
  MODIFY COLUMN remarks VARCHAR(255) NOT NULL DEFAULT 'GTU Attendance Policy';

SHOW COLUMNS FROM attendance_policy_thresholds_demo;

-- ----------------------------------------------------------------------------
-- 2. DML (Data Manipulation Language): INSERT, UPDATE, DELETE
-- ----------------------------------------------------------------------------

-- 2.1 INSERT into isolated demo table
INSERT INTO attendance_policy_thresholds_demo (academic_year_id, min_required_pct, warning_pct, remarks)
VALUES
  (1, 75.00, 80.00, 'GTU Standard 2024-25'),
  (2, 75.00, 82.00, 'GTU Standard 2025-26');

-- 2.2 UPDATE on isolated demo table
UPDATE attendance_policy_thresholds_demo
SET warning_pct = 85.00, remarks = 'Updated GTU Warning Threshold 2025-26'
WHERE academic_year_id = 2;

SELECT * FROM attendance_policy_thresholds_demo;

-- 2.3 DELETE on isolated demo table
DELETE FROM attendance_policy_thresholds_demo
WHERE academic_year_id = 1;

SELECT * FROM attendance_policy_thresholds_demo;

-- 2.4 Safe DROP TABLE of isolated demo table
DROP TABLE attendance_policy_thresholds_demo;

-- 2.5 DML on production attendance inside an isolated ROLLBACK transaction
START TRANSACTION;
  -- Mark student 1 PRESENT in OPEN Lecture #12 (fires BEFORE INSERT & AFTER INSERT audit triggers)
  INSERT INTO attendance (lecture_id, student_id, status, remarks, marked_by_user_id)
  VALUES (12, 1, 'PRESENT', 'Phase 5 DML demo mark', 2);

  -- Update mark from PRESENT -> ABSENT (fires AFTER UPDATE audit trigger)
  UPDATE attendance
  SET status = 'ABSENT', remarks = 'Phase 5 DML demo correction'
  WHERE lecture_id = 12 AND student_id = 1;

  SELECT a.attendance_id, a.lecture_id, a.student_id, a.status, aa.action_type, aa.old_status, aa.new_status
  FROM attendance a
  JOIN attendance_audit aa ON aa.attendance_id = a.attendance_id
  WHERE a.lecture_id = 12 AND a.student_id = 1;
ROLLBACK;

-- ----------------------------------------------------------------------------
-- 3. DQL (Data Query Language): SELECT, WHERE, DISTINCT, ORDER BY, GROUP BY, HAVING
-- ----------------------------------------------------------------------------

-- 3.1 DISTINCT: Unique semesters and divisions that have scheduled subject offerings
SELECT DISTINCT cs.semester, cs.division, ay.year_label
FROM class_sections cs
JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
JOIN subject_offerings so ON so.section_id = cs.section_id
WHERE cs.is_active = 1
ORDER BY ay.year_label DESC, cs.semester ASC, cs.division ASC;

-- 3.2 WHERE + ORDER BY: Closed lectures in August 2025 for CS301
SELECT l.lecture_id, l.lecture_number, l.lecture_date, l.topic, l.status
FROM lectures l
JOIN subject_offerings so ON so.offering_id = l.offering_id
JOIN subjects sub ON sub.subject_id = so.subject_id
WHERE sub.subject_code = 'CS301'
  AND l.status = 'CLOSED'
  AND l.lecture_date BETWEEN '2025-08-01' AND '2025-08-31'
ORDER BY l.lecture_date ASC, l.lecture_number ASC;

-- 3.3 GROUP BY + HAVING: Students whose attendance across closed lectures is below 75%
SELECT
  st.enrollment_no,
  st.full_name,
  COUNT(DISTINCT l.lecture_id) AS total_closed_lectures,
  SUM(CASE WHEN a.status = 'PRESENT' THEN 1 ELSE 0 END) AS present_count,
  ROUND((SUM(CASE WHEN a.status = 'PRESENT' THEN 1 ELSE 0 END) * 100.0) / COUNT(DISTINCT l.lecture_id), 2) AS attendance_pct
FROM student_section_enrollments sse
JOIN students st ON st.student_id = sse.student_id
JOIN subject_offerings so ON so.section_id = sse.section_id
JOIN lectures l
  ON l.offering_id = so.offering_id
  AND l.status = 'CLOSED'
  AND sse.enrolled_from <= l.lecture_date
  AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
  AND sse.enrollment_status <> 'DROPPED'
LEFT JOIN attendance a ON a.lecture_id = l.lecture_id AND a.student_id = st.student_id
GROUP BY st.student_id, st.enrollment_no, st.full_name
HAVING attendance_pct < 75.00
ORDER BY attendance_pct ASC, st.enrollment_no ASC;

-- ----------------------------------------------------------------------------
-- 4. JOINS: INNER JOIN, LEFT JOIN, RIGHT JOIN, Multi-Table Joins
-- ----------------------------------------------------------------------------

-- 4.1 INNER JOIN: Detailed attendance register for Lecture #1
SELECT
  l.lecture_id,
  l.lecture_date,
  sub.subject_code,
  st.enrollment_no,
  st.full_name,
  a.status
FROM attendance a
INNER JOIN lectures l ON l.lecture_id = a.lecture_id
INNER JOIN subject_offerings so ON so.offering_id = l.offering_id
INNER JOIN subjects sub ON sub.subject_id = so.subject_id
INNER JOIN students st ON st.student_id = a.student_id
WHERE l.lecture_id = 1
ORDER BY st.enrollment_no ASC;

-- 4.2 LEFT JOIN: All students enrolled in OPEN Lecture #12 along with current mark (NULL if unmarked)
SELECT
  st.enrollment_no,
  st.full_name,
  sse.roll_number,
  a.status AS current_mark
FROM lectures l
JOIN subject_offerings so ON so.offering_id = l.offering_id
JOIN student_section_enrollments sse
  ON sse.section_id = so.section_id
  AND sse.enrolled_from <= l.lecture_date
  AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
  AND sse.enrollment_status <> 'DROPPED'
JOIN students st ON st.student_id = sse.student_id AND st.is_active = 1
LEFT JOIN attendance a ON a.lecture_id = l.lecture_id AND a.student_id = st.student_id
WHERE l.lecture_id = 12
ORDER BY sse.roll_number ASC;

-- 4.3 RIGHT JOIN: All class sections including sections without subject offerings (e.g., 2024-25 Sem 4 Div A)
SELECT
  cs.section_id,
  ay.year_label,
  cs.semester,
  cs.division,
  COUNT(so.offering_id) AS assigned_offerings
FROM subject_offerings so
RIGHT JOIN class_sections cs ON cs.section_id = so.section_id
JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
GROUP BY cs.section_id, ay.year_label, cs.semester, cs.division
ORDER BY ay.year_label DESC, cs.semester ASC, cs.division ASC;

-- 4.4 Multiple Table Join (7 tables): Complete professor-subject-section-lecture summary
SELECT
  ay.year_label,
  cs.semester,
  cs.division,
  sub.subject_code,
  sub.subject_name,
  p.full_name AS professor_name,
  l.lecture_number,
  l.lecture_date,
  l.status,
  COUNT(a.attendance_id) AS marked_rows
FROM lectures l
JOIN subject_offerings so ON so.offering_id = l.offering_id
JOIN subjects sub ON sub.subject_id = so.subject_id
JOIN professors p ON p.professor_id = so.professor_id
JOIN class_sections cs ON cs.section_id = so.section_id
JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
LEFT JOIN attendance a ON a.lecture_id = l.lecture_id
GROUP BY
  l.lecture_id, ay.year_label, cs.semester, cs.division,
  sub.subject_code, sub.subject_name, p.full_name,
  l.lecture_number, l.lecture_date, l.status
ORDER BY l.lecture_date ASC, l.lecture_id ASC;

-- ----------------------------------------------------------------------------
-- 5. SUBQUERIES, CORRELATED SUBQUERIES & AGGREGATE FUNCTIONS
-- ----------------------------------------------------------------------------

-- 5.1 Aggregate Functions (COUNT, SUM, AVG, MIN, MAX) per Subject across closed lectures
SELECT
  sub.subject_code,
  sub.subject_name,
  COUNT(DISTINCT lec_stats.lecture_id) AS closed_lectures,
  SUM(lec_stats.present_cnt) AS total_present_marks,
  SUM(lec_stats.absent_cnt) AS total_absent_marks,
  ROUND(AVG(lec_stats.lecture_pct), 2) AS avg_lecture_pct,
  MIN(lec_stats.lecture_pct) AS min_lecture_pct,
  MAX(lec_stats.lecture_pct) AS max_lecture_pct
FROM subjects sub
JOIN (
  SELECT
    so.subject_id,
    l.lecture_id,
    SUM(CASE WHEN a.status = 'PRESENT' THEN 1 ELSE 0 END) AS present_cnt,
    SUM(CASE WHEN a.status = 'ABSENT' THEN 1 ELSE 0 END) AS absent_cnt,
    ROUND((SUM(CASE WHEN a.status = 'PRESENT' THEN 1 ELSE 0 END) * 100.0) / COUNT(a.attendance_id), 2) AS lecture_pct
  FROM lectures l
  JOIN subject_offerings so ON so.offering_id = l.offering_id
  JOIN attendance a ON a.lecture_id = l.lecture_id
  WHERE l.status = 'CLOSED'
  GROUP BY so.subject_id, l.lecture_id
) AS lec_stats ON lec_stats.subject_id = sub.subject_id
GROUP BY sub.subject_id, sub.subject_code, sub.subject_name
ORDER BY sub.subject_code ASC;

-- 5.2 Non-Correlated Subquery: Students who have NEVER been marked ABSENT in any closed lecture
SELECT st.student_id, st.enrollment_no, st.full_name
FROM students st
WHERE st.is_active = 1
  AND st.student_id IN (SELECT DISTINCT a.student_id FROM attendance a)
  AND st.student_id NOT IN (
    SELECT DISTINCT a.student_id
    FROM attendance a
    JOIN lectures l ON l.lecture_id = a.lecture_id
    WHERE l.status = 'CLOSED' AND a.status = 'ABSENT'
  )
ORDER BY st.enrollment_no ASC;

-- 5.3 Correlated Subquery: For each active student, fetch their present count and total marked lectures
SELECT
  st.enrollment_no,
  st.full_name,
  (
    SELECT COUNT(*)
    FROM attendance a
    JOIN lectures l ON l.lecture_id = a.lecture_id
    WHERE a.student_id = st.student_id
      AND l.status = 'CLOSED'
      AND a.status = 'PRESENT'
  ) AS present_marks,
  (
    SELECT COUNT(*)
    FROM attendance a
    JOIN lectures l ON l.lecture_id = a.lecture_id
    WHERE a.student_id = st.student_id
      AND l.status = 'CLOSED'
  ) AS total_closed_marks
FROM students st
WHERE st.is_active = 1
ORDER BY st.enrollment_no ASC;
