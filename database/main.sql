
-- STEP 1: CREATE DATABASE
CREATE DATABASE IF NOT EXISTS virtuq_cafe;
USE virtuq_cafe;

-- USERS TABLE
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    phone VARCHAR(15),
    total_tokens INT DEFAULT 0,
    total_served INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- ADMIN TABLE
CREATE TABLE IF NOT EXISTS admin (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- SERVICES TABLE
CREATE TABLE IF NOT EXISTS services (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    avg_time_min INT DEFAULT 5,
    is_active BOOLEAN DEFAULT TRUE,
    total_served INT DEFAULT 0,
    counter_number INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- QUEUE TABLE
CREATE TABLE IF NOT EXISTS queue (
    id INT AUTO_INCREMENT PRIMARY KEY,
    token_number VARCHAR(10) UNIQUE NOT NULL,
    user_id INT NOT NULL,
    service_id INT NOT NULL,
    status ENUM('waiting', 'served', 'cancelled', 'expired') DEFAULT 'waiting',
    estimated_wait_time INT,
    booked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP NULL,
    completed_at TIMESTAMP NULL,
    cancelled_at TIMESTAMP NULL,
    expired_at TIMESTAMP NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE,
    INDEX idx_user_status (user_id, status),
    INDEX idx_service_status (service_id, status),
    INDEX idx_created (booked_at)
);

-- FEEDBACK TABLE
CREATE TABLE IF NOT EXISTS feedback (
    id INT AUTO_INCREMENT PRIMARY KEY,
    token_id INT NOT NULL,
    user_id INT NOT NULL,
    service_id INT NOT NULL,
    rating INT CHECK(rating >= 1 AND rating <= 5),
    comments TEXT,
    cleanliness_rating INT CHECK(cleanliness_rating >= 1 AND cleanliness_rating <= 5),
    staff_rating INT CHECK(staff_rating >= 1 AND staff_rating <= 5),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (token_id) REFERENCES queue(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE,
    INDEX idx_user_service (user_id, service_id),
    INDEX idx_service_rating (service_id, rating)
);

-- NOTIFICATIONS TABLE
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token_id INT,
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    notification_type ENUM('booking_confirmed', 'token_ready', 'queue_update', 'token_expired', 'system_alert') DEFAULT 'system_alert',
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    read_at TIMESTAMP NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (token_id) REFERENCES queue(id) ON DELETE CASCADE,
    INDEX idx_user_read (user_id, is_read),
    INDEX idx_created (created_at),
    INDEX idx_user_created (user_id, created_at)
);

-- QUEUE ANALYTICS TABLE
CREATE TABLE IF NOT EXISTS queue_analytics (
    id INT AUTO_INCREMENT PRIMARY KEY,
    service_id INT NOT NULL,
    date_recorded DATE NOT NULL,
    total_tokens_created INT DEFAULT 0,
    total_tokens_served INT DEFAULT 0,
    total_tokens_cancelled INT DEFAULT 0,
    total_tokens_expired INT DEFAULT 0,
    avg_wait_time_minutes DECIMAL(10, 2),
    avg_service_time_minutes DECIMAL(10, 2),
    peak_hour VARCHAR(5),
    total_customers_served INT DEFAULT 0,
    avg_rating DECIMAL(3, 2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (service_id) REFERENCES services(id) ON DELETE CASCADE,
    INDEX idx_service_date (service_id, date_recorded),
    UNIQUE KEY unique_service_date (service_id, date_recorded)
);


-- Default Services
INSERT INTO services (name, description, avg_time_min, counter_number)
SELECT * FROM (SELECT 'Coffee', 'Premium coffee beverages', 5, 1) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Coffee');
INSERT INTO services (name, description, avg_time_min, counter_number)
SELECT * FROM (SELECT 'Bakery', 'Fresh baked goods and pastries', 3, 2) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Bakery');
INSERT INTO services (name, description, avg_time_min, counter_number)
SELECT * FROM (SELECT 'Smoothies', 'Fresh fruit smoothies and shakes', 7, 3) AS tmp
WHERE NOT EXISTS (SELECT 1 FROM services WHERE name = 'Smoothies');

-- Default Admin
INSERT INTO admin (username, password)
SELECT * FROM (SELECT 'admin', '$2b$12$r8R3c2Q5v5yL2d7Z8X9Y0uB7n6V5c3D2E1F4G7H8I9J0K1L2M3N4O5P6Q') AS tmp
WHERE NOT EXISTS (SELECT 1 FROM admin WHERE username = 'admin');


SHOW TABLES;

-- Optional checks
SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES WHERE TABLE_SCHEMA = 'virtuq_cafe';

-- ============================================================
-- DATABASE SETUP COMPLETE
-- ============================================================
-- Total tables created: 7
--   1. users
--   2. admin
--   3. services
--   4. queue
--   5. feedback
--   6. notifications
--   7. queue_analytics
-- ============================================================
