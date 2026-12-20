-- Run on an empty MySQL 8 database selected by your hosting provider.
-- For existing installations read docs/upgrade.md first.
CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(150) NOT NULL,
  email VARCHAR(254) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS items (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT,
  title VARCHAR(255) NOT NULL,
  description TEXT,
  category VARCHAR(100),
  status ENUM('lost','found') NOT NULL,
  location VARCHAR(255),
  reporter_name VARCHAR(150),
  reporter_contact VARCHAR(150),
  image VARCHAR(255),
  reported_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  approved BOOLEAN NOT NULL DEFAULT FALSE,
  claimed BOOLEAN NOT NULL DEFAULT FALSE,
  claimant_name VARCHAR(150),
  claimed_at DATETIME NULL,
  INDEX visible_items (approved, claimed, reported_at),
  INDEX my_items (user_id, reported_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  action VARCHAR(120) NOT NULL,
  user VARCHAR(150) NOT NULL,
  item_id INT,
  timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS item_photos (
  filename VARCHAR(255) PRIMARY KEY,
  content MEDIUMBLOB NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS password_resets (
  user_id INT PRIMARY KEY,
  digest VARCHAR(255) NOT NULL,
  expires BIGINT NOT NULL,
  attempts INT NOT NULL DEFAULT 0
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
