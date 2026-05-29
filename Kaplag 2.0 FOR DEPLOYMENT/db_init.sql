-- create database and table for the lost & found app
CREATE DATABASE IF NOT EXISTS lostfound CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE lostfound;

CREATE TABLE IF NOT EXISTS items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    category VARCHAR(100),
    status ENUM('lost','found') NOT NULL DEFAULT 'lost',
    location VARCHAR(255),
    reporter_name VARCHAR(150),
    reporter_contact VARCHAR(150),
    image VARCHAR(255),
    reported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    approved BOOLEAN DEFAULT FALSE,
    claimed BOOLEAN DEFAULT FALSE,
    claimant_name VARCHAR(150),
    claimed_at DATETIME NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
