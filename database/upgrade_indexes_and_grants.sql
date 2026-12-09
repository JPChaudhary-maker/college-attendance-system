-- Phase 6: Non-destructive performance indexes and least-privilege SHOW VIEW grant
USE college_attendance_db;

DROP PROCEDURE IF EXISTS sp_apply_missing_indexes;
DELIMITER $$
CREATE PROCEDURE sp_apply_missing_indexes()
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'college_attendance_db' AND TABLE_NAME = 'lectures' AND INDEX_NAME = 'idx_lectures_offering_status_date'
  ) THEN
    CREATE INDEX idx_lectures_offering_status_date ON lectures (offering_id, status, lecture_date);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'college_attendance_db' AND TABLE_NAME = 'attendance' AND INDEX_NAME = 'idx_attendance_lecture_status'
  ) THEN
    CREATE INDEX idx_attendance_lecture_status ON attendance (lecture_id, status);
  END IF;

  IF NOT EXISTS (
    SELECT 1 FROM information_schema.STATISTICS
    WHERE TABLE_SCHEMA = 'college_attendance_db' AND TABLE_NAME = 'attendance_audit' AND INDEX_NAME = 'idx_audit_changed_at'
  ) THEN
    CREATE INDEX idx_audit_changed_at ON attendance_audit (changed_at, action_type);
  END IF;
END$$
DELIMITER ;

CALL sp_apply_missing_indexes();
DROP PROCEDURE IF EXISTS sp_apply_missing_indexes;

GRANT SHOW VIEW ON college_attendance_db.* TO 'ams_app'@'127.0.0.1';
FLUSH PRIVILEGES;
