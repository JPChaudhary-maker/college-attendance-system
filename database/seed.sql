-- Realistic sample seed data for college_attendance_db
-- NOTE: Sample account passwords below are for local development/demo only:
--   Admin (admin@college.edu): Admin@1234
--   Professors (prof.sharma@college.edu, prof.patel@college.edu, prof.iyer@college.edu): Prof@1234
-- Use backend/scripts/manage_accounts.py to create or rotate production credentials.

USE college_attendance_db;

-- 1. Users (1 Admin, 3 Professors)
INSERT INTO users (user_id, username, email, full_name, password_hash, role, is_active) VALUES
(1, 'admin', 'admin@college.edu', 'Dr. Rajesh Kulkarni', '$2b$12$pfORz.L1wrtk2oz9cjB9l.2w0a.GoQnhYpuQCwdaNhUtXapdM9IMG', 'ADMIN', 1),
(2, 'prof.sharma', 'prof.sharma@college.edu', 'Dr. Ananya Sharma', '$2b$12$fmo/xV5hxCncKFfp1eZ.1efAD6Y7mcDXucStjqUGQW00VEGXt5ONS', 'PROFESSOR', 1),
(3, 'prof.patel', 'prof.patel@college.edu', 'Prof. Vikram Patel', '$2b$12$W7R4bNZvHWCa/wKVnOvoZuxvLbsU1qkWSEfrP.4YsW3ln8XEe3RS.', 'PROFESSOR', 1),
(4, 'prof.iyer', 'prof.iyer@college.edu', 'Dr. Meera Iyer', '$2b$12$C5yP/9jEO6j0/gweV23yueusIMrs464BmlRKi1IFnb.THOGUIrJWG', 'PROFESSOR', 1);

-- 2. Professors
INSERT INTO professors (professor_id, user_id, employee_code, full_name, email, phone, designation, department_name, is_active) VALUES
(1, 2, 'CS-P001', 'Dr. Ananya Sharma', 'prof.sharma@college.edu', '+91-9820111201', 'Professor', 'Computer Science & Engineering', 1),
(2, 3, 'CS-P002', 'Prof. Vikram Patel', 'prof.patel@college.edu', '+91-9820111202', 'Associate Professor', 'Computer Science & Engineering', 1),
(3, 4, 'CS-P003', 'Dr. Meera Iyer', 'prof.iyer@college.edu', '+91-9820111203', 'Assistant Professor', 'Computer Science & Engineering', 1);

-- 3. Academic Years
INSERT INTO academic_years (academic_year_id, year_label, start_date, end_date, is_current, is_active) VALUES
(1, '2024-25', '2024-07-01', '2025-06-30', 0, 1),
(2, '2025-26', '2025-07-01', '2026-06-30', 1, 1);

-- 4. Class Sections (Semesters & Divisions)
INSERT INTO class_sections (section_id, academic_year_id, semester, division, program_name, is_active) VALUES
(1, 1, 2, 'A', 'B.Tech Computer Science & Engineering', 1),
(2, 1, 4, 'A', 'B.Tech Computer Science & Engineering', 1),
(3, 2, 3, 'A', 'B.Tech Computer Science & Engineering', 1),
(4, 2, 3, 'B', 'B.Tech Computer Science & Engineering', 1),
(5, 2, 5, 'A', 'B.Tech Computer Science & Engineering', 1);

-- 5. Subjects
INSERT INTO subjects (subject_id, subject_code, subject_name, semester, credits, subject_type, is_active) VALUES
(1, 'CS201', 'Object Oriented Programming', 2, 4, 'THEORY', 1),
(2, 'CS301', 'Data Structures and Algorithms', 3, 4, 'THEORY', 1),
(3, 'CS302', 'Database Management Systems', 3, 4, 'THEORY', 1),
(4, 'CS303', 'Computer Organization', 3, 3, 'THEORY', 1),
(5, 'CS501', 'Operating Systems', 5, 4, 'THEORY', 1),
(6, 'CS502', 'Computer Networks', 5, 4, 'THEORY', 1);

-- 6. Subject Offerings
INSERT INTO subject_offerings (offering_id, subject_id, professor_id, section_id, is_active) VALUES
(1, 2, 1, 3, 1), -- CS301 -> Dr. Ananya Sharma -> 2025-26 Sem 3 Div A
(2, 2, 1, 4, 1), -- CS301 -> Dr. Ananya Sharma -> 2025-26 Sem 3 Div B
(3, 3, 2, 3, 1), -- CS302 -> Prof. Vikram Patel -> 2025-26 Sem 3 Div A
(4, 4, 3, 4, 1), -- CS303 -> Dr. Meera Iyer -> 2025-26 Sem 3 Div B
(5, 5, 1, 5, 1), -- CS501 -> Dr. Ananya Sharma -> 2025-26 Sem 5 Div A
(6, 6, 2, 5, 1), -- CS502 -> Prof. Vikram Patel -> 2025-26 Sem 5 Div A
(7, 1, 3, 1, 1); -- CS201 -> Dr. Meera Iyer -> 2024-25 Sem 2 Div A

-- 7. Students
INSERT INTO students (student_id, enrollment_no, full_name, email, phone, admission_year, is_active) VALUES
(1,  'CS2024001', 'Aarav Deshmukh',   'aarav.deshmukh@student.college.edu',   '+91-9811000001', 2024, 1),
(2,  'CS2024002', 'Diya Nair',        'diya.nair@student.college.edu',        '+91-9811000002', 2024, 1),
(3,  'CS2024003', 'Rohan Verma',      'rohan.verma@student.college.edu',      '+91-9811000003', 2024, 1),
(4,  'CS2024004', 'Sneha Joshi',      'sneha.joshi@student.college.edu',      '+91-9811000004', 2024, 1),
(5,  'CS2024005', 'Kabir Mehta',      'kabir.mehta@student.college.edu',      '+91-9811000005', 2024, 1),
(6,  'CS2024006', 'Priya Singh',      'priya.singh@student.college.edu',      '+91-9811000006', 2024, 1),
(7,  'CS2024007', 'Aditya Kulkarni',  'aditya.kulkarni@student.college.edu',  '+91-9811000007', 2024, 1),
(8,  'CS2024008', 'Ishita Rao',       'ishita.rao@student.college.edu',       '+91-9811000008', 2024, 1),
(9,  'CS2024009', 'Nikhil Bansal',    'nikhil.bansal@student.college.edu',    '+91-9811000009', 2024, 1),
(10, 'CS2024010', 'Tanvi Kapoor',     'tanvi.kapoor@student.college.edu',     '+91-9811000010', 2024, 1),
(11, 'CS2024011', 'Siddharth Jain',   'siddharth.jain@student.college.edu',   '+91-9811000011', 2024, 1),
(12, 'CS2024012', 'Anjali Menon',     'anjali.menon@student.college.edu',     '+91-9811000012', 2024, 1),
(13, 'CS2024013', 'Devansh Gupta',    'devansh.gupta@student.college.edu',    '+91-9811000013', 2024, 1),
(14, 'CS2024014', 'Karan Malhotra',   'karan.malhotra@student.college.edu',   '+91-9811000014', 2024, 0),
(15, 'CS2023001', 'Mehek Chatterjee', 'mehek.chatterjee@student.college.edu', '+91-9811000101', 2023, 1),
(16, 'CS2023002', 'Pranav Gokhale',   'pranav.gokhale@student.college.edu',   '+91-9811000102', 2023, 1),
(17, 'CS2023003', 'Riya Banerjee',    'riya.banerjee@student.college.edu',    '+91-9811000103', 2023, 1),
(18, 'CS2023004', 'Yashwardhan Bose', 'yashwardhan.bose@student.college.edu', '+91-9811000104', 2023, 1);

-- 8. Student Section Enrollments (includes historical division transfer for student 8)
INSERT INTO student_section_enrollments (enrollment_id, student_id, section_id, roll_number, enrolled_from, enrolled_to, enrollment_status) VALUES
-- 2025-26 Sem 3 Div A (students 1..7 active; student 8 until 2025-08-14)
(1,  1,  3, '3A-01', '2025-07-01', NULL,         'ACTIVE'),
(2,  2,  3, '3A-02', '2025-07-01', NULL,         'ACTIVE'),
(3,  3,  3, '3A-03', '2025-07-01', NULL,         'ACTIVE'),
(4,  4,  3, '3A-04', '2025-07-01', NULL,         'ACTIVE'),
(5,  5,  3, '3A-05', '2025-07-01', NULL,         'ACTIVE'),
(6,  6,  3, '3A-06', '2025-07-01', NULL,         'ACTIVE'),
(7,  7,  3, '3A-07', '2025-07-01', NULL,         'ACTIVE'),
(8,  8,  3, '3A-08', '2025-07-01', '2025-08-14', 'TRANSFERRED'),
-- 2025-26 Sem 3 Div B (student 8 transferred in on 2025-08-15; students 9..13 active; student 14 dropped)
(9,  8,  4, '3B-06', '2025-08-15', NULL,         'ACTIVE'),
(10, 9,  4, '3B-01', '2025-07-01', NULL,         'ACTIVE'),
(11, 10, 4, '3B-02', '2025-07-01', NULL,         'ACTIVE'),
(12, 11, 4, '3B-03', '2025-07-01', NULL,         'ACTIVE'),
(13, 12, 4, '3B-04', '2025-07-01', NULL,         'ACTIVE'),
(14, 13, 4, '3B-05', '2025-07-01', NULL,         'ACTIVE'),
(15, 14, 4, '3B-07', '2025-07-01', '2025-07-20', 'DROPPED'),
-- 2025-26 Sem 5 Div A (students 15..18)
(16, 15, 5, '5A-01', '2025-07-01', NULL,         'ACTIVE'),
(17, 16, 5, '5A-02', '2025-07-01', NULL,         'ACTIVE'),
(18, 17, 5, '5A-03', '2025-07-01', NULL,         'ACTIVE'),
(19, 18, 5, '5A-04', '2025-07-01', NULL,         'ACTIVE');

-- 9. Lectures (inserted OPEN first so triggers validate attendance inserts before closing)
INSERT INTO lectures (lecture_id, offering_id, lecture_number, lecture_date, topic, status, created_by_user_id) VALUES
(1,  1, 1, '2025-08-04', 'Asymptotic Complexity & Big-O Analysis',   'OPEN', 2),
(2,  1, 2, '2025-08-11', 'Linked Lists & Memory Representation',     'OPEN', 2),
(3,  1, 3, '2025-08-18', 'Stacks, Queues & Expression Evaluation',   'OPEN', 2),
(4,  1, 4, '2025-08-25', 'Binary Search Trees & Traversals',         'OPEN', 2),
(5,  2, 1, '2025-08-05', 'Asymptotic Complexity & Big-O Analysis',   'OPEN', 2),
(6,  2, 2, '2025-08-19', 'Stacks, Queues & Applications',            'OPEN', 2),
(7,  3, 1, '2025-08-06', 'ER Modeling & Relational Algebra',         'OPEN', 3),
(8,  3, 2, '2025-08-20', 'Normalization (1NF to BCNF)',              'OPEN', 3),
(9,  5, 1, '2025-08-07', 'Process Lifecycle & CPU Scheduling',       'OPEN', 2),
(10, 5, 2, '2025-08-21', 'Deadlocks & Banker Algorithm',             'OPEN', 2),
(11, 4, 1, '2025-08-22', 'Instruction Pipelining & Hazards',         'OPEN', 4),
(12, 1, 5, '2025-09-01', 'AVL Trees & Rotations (In Progress)',      'OPEN', 2);

-- 10. Attendance records (triggers automatically populate attendance_audit)
-- Lecture 1: CS301 Sem 3 Div A (2025-08-04) -> Students 1..8 (student 8 enrolled in Div A until 2025-08-14)
INSERT INTO attendance (lecture_id, student_id, status, remarks, marked_by_user_id) VALUES
(1, 1, 'PRESENT', 'Initial roll call', 2),
(1, 2, 'PRESENT', 'Initial roll call', 2),
(1, 3, 'ABSENT',  'Initial roll call', 2),
(1, 4, 'PRESENT', 'Initial roll call', 2),
(1, 5, 'ABSENT',  'Initial roll call', 2),
(1, 6, 'PRESENT', 'Initial roll call', 2),
(1, 7, 'PRESENT', 'Initial roll call', 2),
(1, 8, 'PRESENT', 'Initial roll call', 2),

-- Lecture 2: CS301 Sem 3 Div A (2025-08-11) -> Students 1..8
(2, 1, 'PRESENT', 'Initial roll call', 2),
(2, 2, 'PRESENT', 'Initial roll call', 2),
(2, 3, 'ABSENT',  'Initial roll call', 2),
(2, 4, 'PRESENT', 'Initial roll call', 2),
(2, 5, 'PRESENT', 'Initial roll call', 2),
(2, 6, 'ABSENT',  'Initial roll call', 2),
(2, 7, 'PRESENT', 'Initial roll call', 2),
(2, 8, 'PRESENT', 'Initial roll call', 2),

-- Lecture 3: CS301 Sem 3 Div A (2025-08-18) -> Students 1..7 (student 8 moved to Div B on 2025-08-15)
(3, 1, 'PRESENT', 'Initial roll call', 2),
(3, 2, 'PRESENT', 'Initial roll call', 2),
(3, 3, 'PRESENT', 'Initial roll call', 2),
(3, 4, 'PRESENT', 'Initial roll call', 2),
(3, 5, 'ABSENT',  'Initial roll call', 2),
(3, 6, 'PRESENT', 'Initial roll call', 2),
(3, 7, 'ABSENT',  'Initial roll call', 2),

-- Lecture 4: CS301 Sem 3 Div A (2025-08-25) -> Students 1..7
(4, 1, 'PRESENT', 'Initial roll call', 2),
(4, 2, 'ABSENT',  'Initial roll call', 2),
(4, 3, 'ABSENT',  'Initial roll call', 2),
(4, 4, 'PRESENT', 'Initial roll call', 2),
(4, 5, 'ABSENT',  'Initial roll call', 2),
(4, 6, 'PRESENT', 'Initial roll call', 2),
(4, 7, 'PRESENT', 'Initial roll call', 2),

-- Lecture 5: CS301 Sem 3 Div B (2025-08-05) -> Students 9..13 (student 8 not yet transferred; 14 dropped)
(5, 9,  'PRESENT', 'Initial roll call', 2),
(5, 10, 'ABSENT',  'Initial roll call', 2),
(5, 11, 'PRESENT', 'Initial roll call', 2),
(5, 12, 'PRESENT', 'Initial roll call', 2),
(5, 13, 'ABSENT',  'Initial roll call', 2),

-- Lecture 6: CS301 Sem 3 Div B (2025-08-19) -> Students 8, 9..13
(6, 8,  'PRESENT', 'Initial roll call', 2),
(6, 9,  'PRESENT', 'Initial roll call', 2),
(6, 10, 'ABSENT',  'Initial roll call', 2),
(6, 11, 'PRESENT', 'Initial roll call', 2),
(6, 12, 'PRESENT', 'Initial roll call', 2),
(6, 13, 'PRESENT', 'Initial roll call', 2),

-- Lecture 7: CS302 Sem 3 Div A (2025-08-06) -> Students 1..8
(7, 1, 'PRESENT', 'Initial roll call', 3),
(7, 2, 'PRESENT', 'Initial roll call', 3),
(7, 3, 'ABSENT',  'Initial roll call', 3),
(7, 4, 'PRESENT', 'Initial roll call', 3),
(7, 5, 'ABSENT',  'Initial roll call', 3),
(7, 6, 'PRESENT', 'Initial roll call', 3),
(7, 7, 'PRESENT', 'Initial roll call', 3),
(7, 8, 'PRESENT', 'Initial roll call', 3),

-- Lecture 8: CS302 Sem 3 Div A (2025-08-20) -> Students 1..7
(8, 1, 'PRESENT', 'Initial roll call', 3),
(8, 2, 'PRESENT', 'Initial roll call', 3),
(8, 3, 'PRESENT', 'Initial roll call', 3),
(8, 4, 'PRESENT', 'Initial roll call', 3),
(8, 5, 'ABSENT',  'Initial roll call', 3),
(8, 6, 'PRESENT', 'Initial roll call', 3),
(8, 7, 'ABSENT',  'Initial roll call', 3),

-- Lecture 9: CS501 Sem 5 Div A (2025-08-07) -> Students 15..18
(9, 15, 'PRESENT', 'Initial roll call', 2),
(9, 16, 'ABSENT',  'Initial roll call', 2),
(9, 17, 'PRESENT', 'Initial roll call', 2),
(9, 18, 'PRESENT', 'Initial roll call', 2),

-- Lecture 10: CS501 Sem 5 Div A (2025-08-21) -> Students 15..18
(10, 15, 'PRESENT', 'Initial roll call', 2),
(10, 16, 'ABSENT',  'Initial roll call', 2),
(10, 17, 'PRESENT', 'Initial roll call', 2),
(10, 18, 'ABSENT',  'Initial roll call', 2),

-- Lecture 11: CS303 Sem 3 Div B (2025-08-22) -> Students 8, 9..13
(11, 8,  'PRESENT', 'Initial roll call', 4),
(11, 9,  'PRESENT', 'Initial roll call', 4),
(11, 10, 'ABSENT',  'Initial roll call', 4),
(11, 11, 'PRESENT', 'Initial roll call', 4),
(11, 12, 'PRESENT', 'Initial roll call', 4),
(11, 13, 'ABSENT',  'Initial roll call', 4);

-- Close completed lectures 1..11 (lecture 12 remains OPEN)
UPDATE lectures
SET status = 'CLOSED',
    closed_at = TIMESTAMP(lecture_date, '11:00:00'),
    closed_by_user_id = created_by_user_id
WHERE lecture_id BETWEEN 1 AND 11;
