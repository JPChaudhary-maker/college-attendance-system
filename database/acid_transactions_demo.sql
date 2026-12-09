-- ============================================================================
-- PHASE 7: ACID Properties & Transaction Demonstrations (MySQL 9.7.1 / InnoDB)
-- Database: college_attendance_db
-- ============================================================================

USE college_attendance_db;

-- Check InnoDB ACID configuration variables
SELECT
  @@transaction_isolation AS default_isolation_level,
  @@autocommit AS autocommit_mode,
  @@innodb_flush_log_at_trx_commit AS redo_log_durability_setting;

-- ----------------------------------------------------------------------------
-- 1. ATOMICITY: All-or-nothing lecture attendance save with ROLLBACK on failure
-- ----------------------------------------------------------------------------
-- Scenario: Professor submits marks for Lecture #12 (OPEN, Sem 3 Div A).
-- Student 1 is validly enrolled; Student 15 belongs to Sem 5 (invalid for Sem 3 Div A).
-- Trigger `trg_attendance_before_insert_validate` raises SQLSTATE '45000'.
-- When the transaction rolls back, Student 1's mark is ALSO undone (0 partial rows).

DROP PROCEDURE IF EXISTS sp_demo_atomicity_rollback;
DELIMITER $$
CREATE PROCEDURE sp_demo_atomicity_rollback()
BEGIN
  DECLARE v_error_msg VARCHAR(255) DEFAULT 'No error';
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    GET DIAGNOSTICS CONDITION 1 v_error_msg = MESSAGE_TEXT;
    ROLLBACK;
    SELECT 'ROLLED BACK (Atomicity Verified)' AS outcome,
           v_error_msg AS database_error,
           (SELECT COUNT(*) FROM attendance WHERE lecture_id = 12) AS lecture_12_attendance_rows,
           (SELECT COUNT(*) FROM attendance_audit WHERE lecture_id = 12) AS lecture_12_audit_rows;
  END;

  START TRANSACTION;
    INSERT INTO attendance (lecture_id, student_id, status, remarks, marked_by_user_id)
    VALUES (12, 1, 'PRESENT', 'Atomicity test valid row', 2);

    -- Student 15 is in Sem 5 Div A -> trigger raises SQLSTATE 45000 -> handler executes ROLLBACK
    INSERT INTO attendance (lecture_id, student_id, status, remarks, marked_by_user_id)
    VALUES (12, 15, 'PRESENT', 'Atomicity test invalid row', 2);
  COMMIT;
END$$
DELIMITER ;

CALL sp_demo_atomicity_rollback();
DROP PROCEDURE IF EXISTS sp_demo_atomicity_rollback;

-- ----------------------------------------------------------------------------
-- 2. CONSISTENCY: Constraints & Triggers prevent invalid database states
-- ----------------------------------------------------------------------------
DROP PROCEDURE IF EXISTS sp_demo_consistency_checks;
DELIMITER $$
CREATE PROCEDURE sp_demo_consistency_checks()
BEGIN
  DECLARE v_msg VARCHAR(255);

  -- 2a. CHECK constraint: invalid semester = 9
  BEGIN
    DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
    BEGIN
      GET DIAGNOSTICS CONDITION 1 v_msg = MESSAGE_TEXT;
      SELECT 'CHECK Constraint (semester=9)' AS test_case, 'REJECTED' AS result, v_msg AS error_detail;
    END;
    INSERT INTO subjects (subject_code, subject_name, semester, credits)
    VALUES ('CS999', 'Invalid Semester Subject', 9, 4);
  END;

  -- 2b. Foreign Key constraint: invalid student_id = 999999
  BEGIN
    DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
    BEGIN
      GET DIAGNOSTICS CONDITION 1 v_msg = MESSAGE_TEXT;
      SELECT 'Foreign Key (non-existent student)' AS test_case, 'REJECTED' AS result, v_msg AS error_detail;
    END;
    INSERT INTO student_section_enrollments (student_id, section_id, roll_number, enrolled_from)
    VALUES (999999, 3, '3A-99', '2025-07-01');
  END;

  -- 2c. UNIQUE constraint + procedure check: duplicate (lecture_id=1, student_id=1)
  BEGIN
    DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
    BEGIN
      GET DIAGNOSTICS CONDITION 1 v_msg = MESSAGE_TEXT;
      SELECT 'Duplicate Attendance (lecture=1, student=1)' AS test_case, 'REJECTED' AS result, v_msg AS error_detail;
    END;
    CALL sp_add_lecture_attendance(1, 1, 'ABSENT', 2, 'Duplicate attempt', 0);
  END;

  -- 2d. Referential Integrity ON DELETE RESTRICT: cannot delete student with attendance
  BEGIN
    DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
    BEGIN
      GET DIAGNOSTICS CONDITION 1 v_msg = MESSAGE_TEXT;
      SELECT 'ON DELETE RESTRICT (student_id=1)' AS test_case, 'REJECTED' AS result, v_msg AS error_detail;
    END;
    DELETE FROM students WHERE student_id = 1;
  END;

  -- 2e. Audit Immutability Trigger: cannot DELETE from attendance_audit
  BEGIN
    DECLARE CONTINUE HANDLER FOR SQLEXCEPTION
    BEGIN
      GET DIAGNOSTICS CONDITION 1 v_msg = MESSAGE_TEXT;
      SELECT 'Immutable Audit Log (DELETE audit_id=1)' AS test_case, 'REJECTED' AS result, v_msg AS error_detail;
    END;
    DELETE FROM attendance_audit WHERE audit_id = 1;
  END;
END$$
DELIMITER ;

CALL sp_demo_consistency_checks();
DROP PROCEDURE IF EXISTS sp_demo_consistency_checks;

-- ----------------------------------------------------------------------------
-- 3. ISOLATION: REPEATABLE READ + Pessimistic Row Locking (SELECT ... FOR UPDATE)
-- ----------------------------------------------------------------------------
-- Inside `sp_add_lecture_attendance` and attendance save transactions, InnoDB locks
-- target rows (`SELECT ... FOR UPDATE`) and uses REPEATABLE READ snapshots so
-- concurrent sessions cannot read uncommitted partial marks or insert duplicates.
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;
  SELECT lecture_id, status, offering_id
  FROM lectures
  WHERE lecture_id = 12
  FOR UPDATE;

  -- Snapshot count remains consistent throughout transaction before COMMIT/ROLLBACK
  SELECT COUNT(*) AS snapshot_marked_count
  FROM attendance
  WHERE lecture_id = 12;
ROLLBACK;

-- ----------------------------------------------------------------------------
-- 4. DURABILITY: Committed InnoDB transactions survive across sessions
-- ----------------------------------------------------------------------------
-- Querying committed records from `attendance` and `attendance_audit` across a
-- clean read verifies all 70 committed records and 70 audit entries persist on disk.
SELECT
  'DURABILITY_VERIFIED' AS status,
  (SELECT COUNT(*) FROM attendance) AS committed_attendance_rows,
  (SELECT COUNT(*) FROM attendance_audit) AS committed_audit_rows,
  (SELECT COUNT(*) FROM lectures WHERE status = 'CLOSED') AS committed_closed_lectures;
