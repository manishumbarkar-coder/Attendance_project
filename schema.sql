CREATE DATABASE IF NOT EXISTS iti_attendance CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE iti_attendance;

CREATE TABLE IF NOT EXISTS users (
 id INT AUTO_INCREMENT PRIMARY KEY,
 username VARCHAR(80) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL,
 role ENUM('admin','instructor') NOT NULL DEFAULT 'instructor',
 active TINYINT(1) NOT NULL DEFAULT 1,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trainees (
 id INT AUTO_INCREMENT PRIMARY KEY,
 roll_no VARCHAR(40) NOT NULL UNIQUE,
 full_name VARCHAR(150) NOT NULL,
 trade VARCHAR(100) NOT NULL,
 batch VARCHAR(50) NOT NULL,
 phone VARCHAR(20),
 active TINYINT(1) NOT NULL DEFAULT 1,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS attendance (
 id INT AUTO_INCREMENT PRIMARY KEY,
 trainee_id INT NOT NULL,
 attendance_date DATE NOT NULL,
 status ENUM('Present','Absent','Leave') NOT NULL,
 marked_by INT,
 created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
 UNIQUE KEY unique_trainee_day (trainee_id, attendance_date),
 CONSTRAINT fk_attendance_trainee FOREIGN KEY (trainee_id) REFERENCES trainees(id),
 CONSTRAINT fk_attendance_user FOREIGN KEY (marked_by) REFERENCES users(id)
);
