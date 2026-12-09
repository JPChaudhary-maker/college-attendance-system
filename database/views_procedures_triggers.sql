-- Views, Functions, Triggers, and Stored Procedures for college_attendance_db

USE college_attendance_db;

-- ============================================================================
-- 1. VIEWS
-- ============================================================================

DROP VIEW IF EXISTS vw_students_below_75;
DROP VIEW IF EXISTS vw_student_attendance_summary;
DROP VIEW IF EXISTS vw_subject_attendance_summary;
DROP VIEW IF EXISTS vw_division_attendance_summary;
DROP VIEW IF EXISTS vw_lecture_attendance_summary;
DROP VIEW IF EXISTS vw_student_subject_attendance;

-- View 1 (Preserved): Lecture-wise attendance summary using historical enrollment dates
CREATE VIEW vw_lecture_attendance_summary AS
SELECT
  l.lecture_id,
  l.offering_id,
  l.lecture_number,
  l.lecture_date,
  l.topic,
  l.status AS lecture_status,
  so.subject_id,
  sub.subject_code,
  sub.subject_name,
  so.professor_id,
  p.full_name AS professor_name,
  cs.section_id,
  cs.academic_year_id,
  ay.year_label,
  cs.semester,
  cs.division,
  COUNT(DISTINCT CASE
    WHEN sse.enrollment_id IS NOT NULL
      AND sse.enrolled_from <= l.lecture_date
      AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
      AND sse.enrollment_status <> 'DROPPED'
      AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
    THEN sse.student_id
  END) AS expected_students,
  COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN a.student_id END) AS present_count,
  COUNT(DISTINCT CASE
    WHEN a.status = 'ABSENT'
      OR (
        l.status = 'CLOSED'
        AND a.attendance_id IS NULL
        AND sse.enrollment_id IS NOT NULL
        AND sse.enrolled_from <= l.lecture_date
        AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
        AND sse.enrollment_status <> 'DROPPED'
        AND st.is_active = 1
      )
    THEN sse.student_id
  END) AS absent_count
FROM lectures l
JOIN subject_offerings so ON so.offering_id = l.offering_id
JOIN subjects sub ON sub.subject_id = so.subject_id
JOIN professors p ON p.professor_id = so.professor_id
JOIN class_sections cs ON cs.section_id = so.section_id
JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
LEFT JOIN student_section_enrollments sse ON sse.section_id = cs.section_id
LEFT JOIN students st ON st.student_id = sse.student_id
LEFT JOIN attendance a ON a.lecture_id = l.lecture_id AND a.student_id = sse.student_id
GROUP BY
  l.lecture_id,
  l.offering_id,
  l.lecture_number,
  l.lecture_date,
  l.topic,
  l.status,
  so.subject_id,
  sub.subject_code,
  sub.subject_name,
  so.professor_id,
  p.full_name,
  cs.section_id,
  cs.academic_year_id,
  ay.year_label,
  cs.semester,
  cs.division;

-- View 2 (Preserved): Student + Subject attendance summary across closed lectures
CREATE VIEW vw_student_subject_attendance AS
SELECT
  st.student_id,
  st.enrollment_no,
  st.full_name AS student_name,
  st.is_active AS student_is_active,
  cs.section_id,
  cs.academic_year_id,
  ay.year_label,
  cs.semester,
  cs.division,
  so.offering_id,
  sub.subject_id,
  sub.subject_code,
  sub.subject_name,
  so.professor_id,
  COUNT(DISTINCT l.lecture_id) AS total_closed_lectures,
  COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) AS present_lectures,
  COUNT(DISTINCT CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN l.lecture_id END) AS absent_lectures,
  ROUND(
    CASE
      WHEN COUNT(DISTINCT l.lecture_id) = 0 THEN 0
      ELSE (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) * 100.0) / COUNT(DISTINCT l.lecture_id)
    END,
    2
  ) AS attendance_percentage
FROM student_section_enrollments sse
JOIN students st ON st.student_id = sse.student_id
JOIN class_sections cs ON cs.section_id = sse.section_id
JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
JOIN subject_offerings so ON so.section_id = cs.section_id
JOIN subjects sub ON sub.subject_id = so.subject_id
JOIN lectures l
  ON l.offering_id = so.offering_id
  AND l.status = 'CLOSED'
  AND sse.enrolled_from <= l.lecture_date
  AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
  AND sse.enrollment_status <> 'DROPPED'
LEFT JOIN attendance a
  ON a.lecture_id = l.lecture_id
  AND a.student_id = st.student_id
GROUP BY
  st.student_id,
  st.enrollment_no,
  st.full_name,
  st.is_active,
  cs.section_id,
  cs.academic_year_id,
  ay.year_label,
  cs.semester,
  cs.division,
  so.offering_id,
  sub.subject_id,
  sub.subject_code,
  sub.subject_name,
  so.professor_id;

-- View 3: Student Attendance Summary across all subjects in enrolled section
CREATE VIEW vw_student_attendance_summary AS
SELECT
  st.student_id,
  st.enrollment_no,
  st.full_name AS student_name,
  st.is_active AS student_is_active,
  cs.section_id,
  cs.academic_year_id,
  ay.year_label,
  cs.semester,
  cs.division,
  sse.roll_number,
  sse.enrollment_status,
  COUNT(DISTINCT CASE
    WHEN l.lecture_id IS NOT NULL AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
    THEN l.lecture_id
  END) AS total_closed_lectures,
  COUNT(DISTINCT CASE
    WHEN l.lecture_id IS NOT NULL AND a.status = 'PRESENT'
    THEN l.lecture_id
  END) AS present_lectures,
  COUNT(DISTINCT CASE
    WHEN l.lecture_id IS NOT NULL
      AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
      AND (a.status <> 'PRESENT' OR a.attendance_id IS NULL)
    THEN l.lecture_id
  END) AS absent_lectures,
  ROUND(
    CASE
      WHEN COUNT(DISTINCT CASE
        WHEN l.lecture_id IS NOT NULL AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
        THEN l.lecture_id
      END) = 0 THEN 0.00
      ELSE (
        COUNT(DISTINCT CASE WHEN l.lecture_id IS NOT NULL AND a.status = 'PRESENT' THEN l.lecture_id END) * 100.0
      ) / COUNT(DISTINCT CASE
        WHEN l.lecture_id IS NOT NULL AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
        THEN l.lecture_id
      END)
    END,
    2
  ) AS attendance_percentage
FROM student_section_enrollments sse
JOIN students st ON st.student_id = sse.student_id
JOIN class_sections cs ON cs.section_id = sse.section_id
JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
LEFT JOIN subject_offerings so ON so.section_id = cs.section_id
LEFT JOIN lectures l
  ON l.offering_id = so.offering_id
  AND l.status = 'CLOSED'
  AND sse.enrolled_from <= l.lecture_date
  AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
LEFT JOIN attendance a
  ON a.lecture_id = l.lecture_id
  AND a.student_id = st.student_id
WHERE sse.enrollment_status <> 'DROPPED'
GROUP BY
  st.student_id,
  st.enrollment_no,
  st.full_name,
  st.is_active,
  cs.section_id,
  cs.academic_year_id,
  ay.year_label,
  cs.semester,
  cs.division,
  sse.roll_number,
  sse.enrollment_status;

-- View 4: Subject-wise Attendance Summary
CREATE VIEW vw_subject_attendance_summary AS
SELECT
  sub.subject_id,
  sub.subject_code,
  sub.subject_name,
  sub.semester,
  sub.credits,
  sub.subject_type,
  sub.is_active,
  COUNT(DISTINCT l.lecture_id) AS total_closed_lectures,
  COUNT(DISTINCT CASE
    WHEN l.lecture_id IS NOT NULL
      AND sse.enrollment_id IS NOT NULL
      AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
    THEN CONCAT(l.lecture_id, ':', st.student_id)
  END) AS total_records,
  COUNT(DISTINCT CASE
    WHEN l.lecture_id IS NOT NULL AND a.status = 'PRESENT'
    THEN CONCAT(l.lecture_id, ':', st.student_id)
  END) AS present_count,
  COUNT(DISTINCT CASE
    WHEN l.lecture_id IS NOT NULL
      AND sse.enrollment_id IS NOT NULL
      AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
      AND (a.status <> 'PRESENT' OR a.attendance_id IS NULL)
    THEN CONCAT(l.lecture_id, ':', st.student_id)
  END) AS absent_count,
  ROUND(
    CASE
      WHEN COUNT(DISTINCT CASE
        WHEN l.lecture_id IS NOT NULL
          AND sse.enrollment_id IS NOT NULL
          AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
        THEN CONCAT(l.lecture_id, ':', st.student_id)
      END) = 0 THEN 0.00
      ELSE (
        COUNT(DISTINCT CASE
          WHEN l.lecture_id IS NOT NULL AND a.status = 'PRESENT'
          THEN CONCAT(l.lecture_id, ':', st.student_id)
        END) * 100.0
      ) / COUNT(DISTINCT CASE
        WHEN l.lecture_id IS NOT NULL
          AND sse.enrollment_id IS NOT NULL
          AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
        THEN CONCAT(l.lecture_id, ':', st.student_id)
      END)
    END,
    2
  ) AS attendance_percentage
FROM subjects sub
LEFT JOIN subject_offerings so ON so.subject_id = sub.subject_id
LEFT JOIN lectures l ON l.offering_id = so.offering_id AND l.status = 'CLOSED'
LEFT JOIN student_section_enrollments sse
  ON sse.section_id = so.section_id
  AND sse.enrolled_from <= l.lecture_date
  AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
  AND sse.enrollment_status <> 'DROPPED'
LEFT JOIN students st ON st.student_id = sse.student_id
LEFT JOIN attendance a ON a.lecture_id = l.lecture_id AND a.student_id = st.student_id
GROUP BY
  sub.subject_id,
  sub.subject_code,
  sub.subject_name,
  sub.semester,
  sub.credits,
  sub.subject_type,
  sub.is_active;

-- View 5: Division-wise Attendance Summary
CREATE VIEW vw_division_attendance_summary AS
SELECT
  cs.section_id,
  cs.academic_year_id,
  ay.year_label,
  cs.semester,
  cs.division,
  cs.program_name,
  cs.is_active,
  COUNT(DISTINCT CASE
    WHEN sse_active.enrollment_status = 'ACTIVE' AND st_active.is_active = 1
    THEN st_active.student_id
  END) AS active_students,
  COUNT(DISTINCT l.lecture_id) AS total_closed_lectures,
  COUNT(DISTINCT CASE
    WHEN l.lecture_id IS NOT NULL AND a.status = 'PRESENT'
    THEN CONCAT(l.lecture_id, ':', st_lec.student_id)
  END) AS present_count,
  COUNT(DISTINCT CASE
    WHEN l.lecture_id IS NOT NULL
      AND sse_lec.enrollment_id IS NOT NULL
      AND (st_lec.is_active = 1 OR a.attendance_id IS NOT NULL)
      AND (a.status <> 'PRESENT' OR a.attendance_id IS NULL)
    THEN CONCAT(l.lecture_id, ':', st_lec.student_id)
  END) AS absent_count,
  ROUND(
    CASE
      WHEN COUNT(DISTINCT CASE
        WHEN l.lecture_id IS NOT NULL
          AND sse_lec.enrollment_id IS NOT NULL
          AND (st_lec.is_active = 1 OR a.attendance_id IS NOT NULL)
        THEN CONCAT(l.lecture_id, ':', st_lec.student_id)
      END) = 0 THEN 0.00
      ELSE (
        COUNT(DISTINCT CASE
          WHEN l.lecture_id IS NOT NULL AND a.status = 'PRESENT'
          THEN CONCAT(l.lecture_id, ':', st_lec.student_id)
        END) * 100.0
      ) / COUNT(DISTINCT CASE
        WHEN l.lecture_id IS NOT NULL
          AND sse_lec.enrollment_id IS NOT NULL
          AND (st_lec.is_active = 1 OR a.attendance_id IS NOT NULL)
        THEN CONCAT(l.lecture_id, ':', st_lec.student_id)
      END)
    END,
    2
  ) AS attendance_percentage
FROM class_sections cs
JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
LEFT JOIN student_section_enrollments sse_active ON sse_active.section_id = cs.section_id
LEFT JOIN students st_active ON st_active.student_id = sse_active.student_id
LEFT JOIN subject_offerings so ON so.section_id = cs.section_id
LEFT JOIN lectures l ON l.offering_id = so.offering_id AND l.status = 'CLOSED'
LEFT JOIN student_section_enrollments sse_lec
  ON sse_lec.section_id = cs.section_id
  AND sse_lec.enrolled_from <= l.lecture_date
  AND (sse_lec.enrolled_to IS NULL OR sse_lec.enrolled_to >= l.lecture_date)
  AND sse_lec.enrollment_status <> 'DROPPED'
LEFT JOIN students st_lec ON st_lec.student_id = sse_lec.student_id
LEFT JOIN attendance a ON a.lecture_id = l.lecture_id AND a.student_id = st_lec.student_id
GROUP BY
  cs.section_id,
  cs.academic_year_id,
  ay.year_label,
  cs.semester,
  cs.division,
  cs.program_name,
  cs.is_active;

-- View 6: Students Below 75% Attendance
CREATE VIEW vw_students_below_75 AS
SELECT
  student_id,
  enrollment_no,
  student_name,
  student_is_active,
  section_id,
  academic_year_id,
  year_label,
  semester,
  division,
  roll_number,
  total_closed_lectures,
  present_lectures,
  absent_lectures,
  attendance_percentage
FROM vw_student_attendance_summary
WHERE total_closed_lectures > 0
  AND attendance_percentage < 75.00;


-- ============================================================================
-- 2. STORED FUNCTIONS
-- ============================================================================

DROP FUNCTION IF EXISTS fn_calculate_student_attendance_pct;

DELIMITER $$

-- Function: Calculate student attendance percentage across closed lectures
-- Optional filters: p_academic_year_id (NULL = all years), p_subject_id (NULL = all subjects)
CREATE FUNCTION fn_calculate_student_attendance_pct(
  p_student_id INT,
  p_academic_year_id INT,
  p_subject_id INT
)
RETURNS DECIMAL(5,2)
DETERMINISTIC
READS SQL DATA
BEGIN
  DECLARE v_total INT DEFAULT 0;
  DECLARE v_present INT DEFAULT 0;

  SELECT
    COUNT(DISTINCT l.lecture_id),
    COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END)
  INTO v_total, v_present
  FROM student_section_enrollments sse
  JOIN students st ON st.student_id = sse.student_id
  JOIN class_sections cs ON cs.section_id = sse.section_id
  JOIN subject_offerings so ON so.section_id = cs.section_id
  JOIN lectures l
    ON l.offering_id = so.offering_id
    AND l.status = 'CLOSED'
    AND sse.enrolled_from <= l.lecture_date
    AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
    AND sse.enrollment_status <> 'DROPPED'
  LEFT JOIN attendance a
    ON a.lecture_id = l.lecture_id
    AND a.student_id = st.student_id
  WHERE sse.student_id = p_student_id
    AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
    AND (p_academic_year_id IS NULL OR cs.academic_year_id = p_academic_year_id)
    AND (p_subject_id IS NULL OR so.subject_id = p_subject_id);

  IF v_total = 0 THEN
    RETURN 0.00;
  END IF;

  RETURN ROUND((v_present * 100.0) / v_total, 2);
END$$

DELIMITER ;


-- ============================================================================
-- 3. TRIGGERS
-- ============================================================================

DROP TRIGGER IF EXISTS trg_attendance_before_insert_validate;
DROP TRIGGER IF EXISTS trg_attendance_before_update_validate;
DROP TRIGGER IF EXISTS trg_attendance_before_delete_prevent;
DROP TRIGGER IF EXISTS trg_attendance_after_insert_audit;
DROP TRIGGER IF EXISTS trg_attendance_after_update_audit;
DROP TRIGGER IF EXISTS trg_attendance_audit_before_update_immutable;
DROP TRIGGER IF EXISTS trg_attendance_audit_before_delete_immutable;
DROP TRIGGER IF EXISTS trg_lectures_before_update_close_check;
DROP TRIGGER IF EXISTS trg_subject_offerings_before_insert_sem_check;
DROP TRIGGER IF EXISTS trg_subject_offerings_before_update_sem_check;

DELIMITER $$

-- Enforce open lecture + valid historical enrollment before inserting attendance
CREATE TRIGGER trg_attendance_before_insert_validate
BEFORE INSERT ON attendance
FOR EACH ROW
BEGIN
  DECLARE v_lecture_status VARCHAR(10);
  DECLARE v_lecture_date DATE;
  DECLARE v_section_id INT;
  DECLARE v_is_enrolled INT DEFAULT 0;

  SELECT l.status, l.lecture_date, so.section_id
    INTO v_lecture_status, v_lecture_date, v_section_id
  FROM lectures l
  JOIN subject_offerings so ON so.offering_id = l.offering_id
  WHERE l.lecture_id = NEW.lecture_id;

  IF v_lecture_status IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Lecture does not exist.';
  END IF;

  IF v_lecture_status = 'CLOSED' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot insert attendance for a closed lecture.';
  END IF;

  SELECT COUNT(*)
    INTO v_is_enrolled
  FROM student_section_enrollments sse
  JOIN students st ON st.student_id = sse.student_id
  WHERE sse.student_id = NEW.student_id
    AND sse.section_id = v_section_id
    AND sse.enrolled_from <= v_lecture_date
    AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= v_lecture_date)
    AND sse.enrollment_status <> 'DROPPED'
    AND st.is_active = 1;

  IF v_is_enrolled = 0 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Student is not actively enrolled in this section on the lecture date.';
  END IF;
END$$

-- Prevent attendance edits once lecture is closed
CREATE TRIGGER trg_attendance_before_update_validate
BEFORE UPDATE ON attendance
FOR EACH ROW
BEGIN
  DECLARE v_lecture_status VARCHAR(10);

  SELECT l.status
    INTO v_lecture_status
  FROM lectures l
  WHERE l.lecture_id = NEW.lecture_id;

  IF v_lecture_status = 'CLOSED' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Attendance for closed lectures cannot be modified.';
  END IF;
END$$

-- Prevent deletion of recorded attendance rows to preserve audit integrity
CREATE TRIGGER trg_attendance_before_delete_prevent
BEFORE DELETE ON attendance
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Attendance records cannot be deleted once recorded.';
END$$

-- Automatically audit inserts into attendance_audit
CREATE TRIGGER trg_attendance_after_insert_audit
AFTER INSERT ON attendance
FOR EACH ROW
BEGIN
  INSERT INTO attendance_audit (
    attendance_id,
    lecture_id,
    student_id,
    action_type,
    old_status,
    new_status,
    changed_by_user_id,
    change_reason
  ) VALUES (
    NEW.attendance_id,
    NEW.lecture_id,
    NEW.student_id,
    'INSERT',
    NULL,
    NEW.status,
    NEW.marked_by_user_id,
    COALESCE(NEW.remarks, 'Initial attendance mark')
  );
END$$

-- Automatically audit updates into attendance_audit when status changes
CREATE TRIGGER trg_attendance_after_update_audit
AFTER UPDATE ON attendance
FOR EACH ROW
BEGIN
  IF OLD.status <> NEW.status THEN
    INSERT INTO attendance_audit (
      attendance_id,
      lecture_id,
      student_id,
      action_type,
      old_status,
      new_status,
      changed_by_user_id,
      change_reason
    ) VALUES (
      NEW.attendance_id,
      NEW.lecture_id,
      NEW.student_id,
      'UPDATE',
      OLD.status,
      NEW.status,
      NEW.marked_by_user_id,
      COALESCE(NEW.remarks, 'Attendance status updated')
    );
  END IF;
END$$

-- Enforce append-only immutability on attendance_audit
CREATE TRIGGER trg_attendance_audit_before_update_immutable
BEFORE UPDATE ON attendance_audit
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Audit log entries are immutable and cannot be modified.';
END$$

CREATE TRIGGER trg_attendance_audit_before_delete_immutable
BEFORE DELETE ON attendance_audit
FOR EACH ROW
BEGIN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Audit log entries are immutable and cannot be deleted.';
END$$

-- Prevent closing a lecture until every enrolled active student has a recorded status
CREATE TRIGGER trg_lectures_before_update_close_check
BEFORE UPDATE ON lectures
FOR EACH ROW
BEGIN
  DECLARE v_section_id INT;
  DECLARE v_missing_count INT DEFAULT 0;

  IF OLD.status = 'CLOSED' AND NEW.status = 'OPEN' THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Closed lectures cannot be reopened.';
  END IF;

  IF OLD.status = 'OPEN' AND NEW.status = 'CLOSED' THEN
    SELECT so.section_id
      INTO v_section_id
    FROM subject_offerings so
    WHERE so.offering_id = NEW.offering_id;

    SELECT COUNT(DISTINCT sse.student_id)
      INTO v_missing_count
    FROM student_section_enrollments sse
    JOIN students st ON st.student_id = sse.student_id
    LEFT JOIN attendance a
      ON a.lecture_id = NEW.lecture_id
      AND a.student_id = sse.student_id
    WHERE sse.section_id = v_section_id
      AND sse.enrolled_from <= NEW.lecture_date
      AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= NEW.lecture_date)
      AND sse.enrollment_status <> 'DROPPED'
      AND st.is_active = 1
      AND a.attendance_id IS NULL;

    IF v_missing_count > 0 THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cannot close lecture until all enrolled students have an attendance status.';
    END IF;
  END IF;
END$$

-- Enforce subject semester == class section semester on subject_offerings
CREATE TRIGGER trg_subject_offerings_before_insert_sem_check
BEFORE INSERT ON subject_offerings
FOR EACH ROW
BEGIN
  DECLARE v_sub_sem TINYINT UNSIGNED;
  DECLARE v_sec_sem TINYINT UNSIGNED;

  SELECT semester INTO v_sub_sem FROM subjects WHERE subject_id = NEW.subject_id;
  SELECT semester INTO v_sec_sem FROM class_sections WHERE section_id = NEW.section_id;

  IF v_sub_sem IS NOT NULL AND v_sec_sem IS NOT NULL AND v_sub_sem <> v_sec_sem THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Subject semester must match class section semester.';
  END IF;
END$$

CREATE TRIGGER trg_subject_offerings_before_update_sem_check
BEFORE UPDATE ON subject_offerings
FOR EACH ROW
BEGIN
  DECLARE v_sub_sem TINYINT UNSIGNED;
  DECLARE v_sec_sem TINYINT UNSIGNED;

  SELECT semester INTO v_sub_sem FROM subjects WHERE subject_id = NEW.subject_id;
  SELECT semester INTO v_sec_sem FROM class_sections WHERE section_id = NEW.section_id;

  IF v_sub_sem IS NOT NULL AND v_sec_sem IS NOT NULL AND v_sub_sem <> v_sec_sem THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Subject semester must match class section semester.';
  END IF;
END$$

DELIMITER ;


-- ============================================================================
-- 4. STORED PROCEDURES
-- ============================================================================

DROP PROCEDURE IF EXISTS sp_get_lecture_roster;
DROP PROCEDURE IF EXISTS sp_get_students_below_threshold;
DROP PROCEDURE IF EXISTS sp_add_lecture_attendance;
DROP PROCEDURE IF EXISTS sp_generate_student_attendance_report;
DROP PROCEDURE IF EXISTS sp_generate_subject_attendance_report;
DROP PROCEDURE IF EXISTS sp_get_database_triggers;

DELIMITER $$

-- Procedure 1 (Preserved): Fetch lecture roster with historical enrollment check
CREATE PROCEDURE sp_get_lecture_roster(IN p_lecture_id INT)
BEGIN
  SELECT
    st.student_id,
    st.enrollment_no,
    st.full_name,
    st.email,
    st.phone,
    st.is_active AS student_is_active,
    sse.enrollment_id,
    sse.roll_number,
    sse.enrolled_from,
    sse.enrolled_to,
    sse.enrollment_status,
    a.attendance_id,
    a.status AS attendance_status,
    a.remarks,
    a.marked_at
  FROM lectures l
  JOIN subject_offerings so ON so.offering_id = l.offering_id
  JOIN student_section_enrollments sse ON sse.section_id = so.section_id
  JOIN students st ON st.student_id = sse.student_id
  LEFT JOIN attendance a
    ON a.lecture_id = l.lecture_id
    AND a.student_id = st.student_id
  WHERE l.lecture_id = p_lecture_id
    AND sse.enrolled_from <= l.lecture_date
    AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
    AND sse.enrollment_status <> 'DROPPED'
    AND (st.is_active = 1 OR a.attendance_id IS NOT NULL)
  ORDER BY sse.roll_number ASC, st.enrollment_no ASC;
END$$

-- Procedure 2 (Preserved): Students below threshold
CREATE PROCEDURE sp_get_students_below_threshold(
  IN p_threshold DECIMAL(5,2),
  IN p_academic_year_id INT,
  IN p_semester INT,
  IN p_section_id INT,
  IN p_subject_id INT
)
BEGIN
  SELECT
    st.student_id,
    st.enrollment_no,
    st.full_name AS student_name,
    cs.academic_year_id,
    ay.year_label,
    cs.semester,
    cs.division,
    COUNT(DISTINCT l.lecture_id) AS total_lectures,
    COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) AS present_lectures,
    COUNT(DISTINCT CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN l.lecture_id END) AS absent_lectures,
    ROUND(
      (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) * 100.0) / COUNT(DISTINCT l.lecture_id),
      2
    ) AS attendance_percentage
  FROM student_section_enrollments sse
  JOIN students st ON st.student_id = sse.student_id
  JOIN class_sections cs ON cs.section_id = sse.section_id
  JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
  JOIN subject_offerings so ON so.section_id = cs.section_id
  JOIN lectures l
    ON l.offering_id = so.offering_id
    AND l.status = 'CLOSED'
    AND sse.enrolled_from <= l.lecture_date
    AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
    AND sse.enrollment_status <> 'DROPPED'
  LEFT JOIN attendance a
    ON a.lecture_id = l.lecture_id
    AND a.student_id = st.student_id
  WHERE (p_academic_year_id IS NULL OR cs.academic_year_id = p_academic_year_id)
    AND (p_semester IS NULL OR cs.semester = p_semester)
    AND (p_section_id IS NULL OR cs.section_id = p_section_id)
    AND (p_subject_id IS NULL OR so.subject_id = p_subject_id)
  GROUP BY
    st.student_id,
    st.enrollment_no,
    st.full_name,
    cs.academic_year_id,
    ay.year_label,
    cs.semester,
    cs.division
  HAVING COUNT(DISTINCT l.lecture_id) > 0
     AND attendance_percentage < p_threshold
  ORDER BY attendance_percentage ASC, st.enrollment_no ASC;
END$$

-- Procedure 3: Add (or explicitly update when p_allow_update=1) attendance for a lecture
CREATE PROCEDURE sp_add_lecture_attendance(
  IN p_lecture_id INT,
  IN p_student_id INT,
  IN p_status VARCHAR(10),
  IN p_marked_by_user_id INT,
  IN p_remarks VARCHAR(255),
  IN p_allow_update TINYINT(1)
)
BEGIN
  DECLARE v_existing_id INT DEFAULT NULL;
  DECLARE v_action VARCHAR(20) DEFAULT 'INSERTED';

  IF p_status NOT IN ('PRESENT', 'ABSENT') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Invalid attendance status. Must be PRESENT or ABSENT.';
  END IF;

  SELECT attendance_id
    INTO v_existing_id
  FROM attendance
  WHERE lecture_id = p_lecture_id
    AND student_id = p_student_id
  FOR UPDATE;

  IF v_existing_id IS NOT NULL THEN
    IF COALESCE(p_allow_update, 0) = 0 THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Duplicate attendance record: student is already marked for this lecture.';
    END IF;

    UPDATE attendance
    SET status = p_status,
        remarks = COALESCE(NULLIF(TRIM(p_remarks), ''), 'Attendance corrected via procedure'),
        marked_by_user_id = p_marked_by_user_id,
        marked_at = NOW()
    WHERE attendance_id = v_existing_id;
    SET v_action = 'UPDATED';
  ELSE
    INSERT INTO attendance (
      lecture_id,
      student_id,
      status,
      remarks,
      marked_by_user_id,
      marked_at
    ) VALUES (
      p_lecture_id,
      p_student_id,
      p_status,
      COALESCE(NULLIF(TRIM(p_remarks), ''), 'Manual lecture roll call'),
      p_marked_by_user_id,
      NOW()
    );
    SET v_existing_id = LAST_INSERT_ID();
    SET v_action = 'INSERTED';
  END IF;

  SELECT
    v_existing_id AS attendance_id,
    p_lecture_id AS lecture_id,
    p_student_id AS student_id,
    p_status AS status,
    v_action AS action_taken;
END$$

-- Procedure 4: Generate student attendance report
CREATE PROCEDURE sp_generate_student_attendance_report(
  IN p_academic_year_id INT,
  IN p_semester INT,
  IN p_section_id INT,
  IN p_student_id INT,
  IN p_date_from DATE,
  IN p_date_to DATE
)
BEGIN
  SELECT
    st.student_id,
    st.enrollment_no,
    st.full_name AS student_name,
    cs.section_id,
    cs.academic_year_id,
    ay.year_label,
    cs.semester,
    cs.division,
    COUNT(DISTINCT l.lecture_id) AS total_lectures,
    COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) AS present_lectures,
    COUNT(DISTINCT CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN l.lecture_id END) AS absent_lectures,
    ROUND(
      CASE
        WHEN COUNT(DISTINCT l.lecture_id) = 0 THEN 0.00
        ELSE (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) * 100.0) / COUNT(DISTINCT l.lecture_id)
      END,
      2
    ) AS attendance_percentage,
    CASE
      WHEN COUNT(DISTINCT l.lecture_id) > 0
        AND ((COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN l.lecture_id END) * 100.0) / COUNT(DISTINCT l.lecture_id)) < 75.00
      THEN 1 ELSE 0
    END AS below_threshold
  FROM student_section_enrollments sse
  JOIN students st ON st.student_id = sse.student_id
  JOIN class_sections cs ON cs.section_id = sse.section_id
  JOIN academic_years ay ON ay.academic_year_id = cs.academic_year_id
  JOIN subject_offerings so ON so.section_id = cs.section_id
  JOIN lectures l
    ON l.offering_id = so.offering_id
    AND l.status = 'CLOSED'
    AND sse.enrolled_from <= l.lecture_date
    AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
    AND sse.enrollment_status <> 'DROPPED'
  LEFT JOIN attendance a
    ON a.lecture_id = l.lecture_id
    AND a.student_id = st.student_id
  WHERE (st.is_active = 1 OR a.attendance_id IS NOT NULL)
    AND (p_academic_year_id IS NULL OR cs.academic_year_id = p_academic_year_id)
    AND (p_semester IS NULL OR cs.semester = p_semester)
    AND (p_section_id IS NULL OR cs.section_id = p_section_id)
    AND (p_student_id IS NULL OR st.student_id = p_student_id)
    AND (p_date_from IS NULL OR l.lecture_date >= p_date_from)
    AND (p_date_to IS NULL OR l.lecture_date <= p_date_to)
  GROUP BY
    st.student_id,
    st.enrollment_no,
    st.full_name,
    cs.section_id,
    cs.academic_year_id,
    ay.year_label,
    cs.semester,
    cs.division
  ORDER BY cs.semester ASC, cs.division ASC, st.enrollment_no ASC;
END$$

-- Procedure 5: Generate subject-wise attendance report
CREATE PROCEDURE sp_generate_subject_attendance_report(
  IN p_academic_year_id INT,
  IN p_semester INT,
  IN p_section_id INT,
  IN p_subject_id INT,
  IN p_professor_id INT,
  IN p_date_from DATE,
  IN p_date_to DATE
)
BEGIN
  SELECT
    sub.subject_id,
    sub.subject_code,
    sub.subject_name,
    sub.semester,
    COUNT(DISTINCT l.lecture_id) AS total_lectures,
    COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id)) AS total_records,
    COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) AS present_count,
    COUNT(DISTINCT CASE WHEN a.status <> 'PRESENT' OR a.attendance_id IS NULL THEN CONCAT(l.lecture_id, ':', st.student_id) END) AS absent_count,
    ROUND(
      CASE
        WHEN COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id)) = 0 THEN 0.00
        ELSE (COUNT(DISTINCT CASE WHEN a.status = 'PRESENT' THEN CONCAT(l.lecture_id, ':', st.student_id) END) * 100.0)
             / COUNT(DISTINCT CONCAT(l.lecture_id, ':', st.student_id))
      END,
      2
    ) AS attendance_percentage
  FROM subjects sub
  JOIN subject_offerings so ON so.subject_id = sub.subject_id
  JOIN class_sections cs ON cs.section_id = so.section_id
  JOIN lectures l ON l.offering_id = so.offering_id AND l.status = 'CLOSED'
  JOIN student_section_enrollments sse
    ON sse.section_id = cs.section_id
    AND sse.enrolled_from <= l.lecture_date
    AND (sse.enrolled_to IS NULL OR sse.enrolled_to >= l.lecture_date)
    AND sse.enrollment_status <> 'DROPPED'
  JOIN students st ON st.student_id = sse.student_id
  LEFT JOIN attendance a ON a.lecture_id = l.lecture_id AND a.student_id = st.student_id
  WHERE (st.is_active = 1 OR a.attendance_id IS NOT NULL)
    AND (p_academic_year_id IS NULL OR cs.academic_year_id = p_academic_year_id)
    AND (p_semester IS NULL OR cs.semester = p_semester)
    AND (p_section_id IS NULL OR cs.section_id = p_section_id)
    AND (p_subject_id IS NULL OR sub.subject_id = p_subject_id)
    AND (p_professor_id IS NULL OR so.professor_id = p_professor_id)
    AND (p_date_from IS NULL OR l.lecture_date >= p_date_from)
    AND (p_date_to IS NULL OR l.lecture_date <= p_date_to)
  GROUP BY sub.subject_id, sub.subject_code, sub.subject_name, sub.semester
  ORDER BY sub.semester ASC, sub.subject_code ASC;
END$$

-- Procedure 6: Least-privilege trigger metadata inspection for Database Console
CREATE DEFINER=`root`@`localhost` PROCEDURE sp_get_database_triggers()
SQL SECURITY DEFINER
BEGIN
  SELECT
    TRIGGER_NAME AS trigger_name,
    EVENT_OBJECT_TABLE AS table_name,
    ACTION_TIMING AS action_timing,
    EVENT_MANIPULATION AS event_manipulation,
    ACTION_STATEMENT AS action_statement
  FROM information_schema.TRIGGERS
  WHERE TRIGGER_SCHEMA = 'college_attendance_db'
  ORDER BY EVENT_OBJECT_TABLE ASC, ACTION_TIMING ASC, EVENT_MANIPULATION ASC, TRIGGER_NAME ASC;
END$$

DELIMITER ;
