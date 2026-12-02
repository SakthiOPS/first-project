-- Run once in MySQL Workbench or the mysql shell as root:
--   mysql -u root -p < scripts\create_database.sql
-- CHANGE THE PASSWORD below, then put the same value in backend\.env (DB_PASSWORD).

CREATE DATABASE IF NOT EXISTS nisha_pos CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'nisha_user'@'localhost' IDENTIFIED BY 'change_me_db_password';

GRANT ALL PRIVILEGES ON nisha_pos.* TO 'nisha_user'@'localhost';
-- Django's test runner creates and drops a database called test_nisha_pos:
GRANT ALL PRIVILEGES ON `test\_nisha\_pos`.* TO 'nisha_user'@'localhost';
FLUSH PRIVILEGES;
