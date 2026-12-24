use `skybook`;
-- SkyBook schema + Indian demo seed. Flight dates are placeholders:
-- config.py shifts them into the near future on first run (and whenever
-- they go stale), preserving time of day and duration. On first app boot
-- rich_seed.py idempotently adds the full demo data set (24 users, 90
-- extra past/upcoming flights, ~180 tickets/payments; seed_key columns
-- mark managed rows so redeploys never duplicate them).

CREATE TABLE Admin (
    admin_id INT PRIMARY KEY, admin_name VARCHAR(100),
    admin_email VARCHAR(100), admin_pwd VARCHAR(255)
);
CREATE TABLE Airline (airline_id INT PRIMARY KEY, name VARCHAR(100), seats INT);
CREATE TABLE Cities (city VARCHAR(100) PRIMARY KEY);
CREATE TABLE Airport (
    airport_id INT PRIMARY KEY, name VARCHAR(100), city VARCHAR(100),
    country VARCHAR(100), code VARCHAR(10)
);
CREATE TABLE Users (
    user_id INT PRIMARY KEY, username VARCHAR(50), email VARCHAR(100),
    password VARCHAR(255), loyalty_id INT
);
CREATE TABLE LoyaltyProgram (
    loyalty_id INT PRIMARY KEY, user_id INT, points INT, tier_level VARCHAR(50),
    FOREIGN KEY (user_id) REFERENCES Users(user_id)
);
CREATE TABLE Staff (staff_id INT PRIMARY KEY, name VARCHAR(100), position VARCHAR(50));
CREATE TABLE Flight (
    flight_id INT PRIMARY KEY, arrival TIMESTAMP, departure TIMESTAMP,
    destination VARCHAR(100), source VARCHAR(100), airline VARCHAR(100),
    seats INT, duration DECIMAL(5,2), price DECIMAL(10,2), status VARCHAR(50),
    issue TEXT, last_seat INT, bus_seats INT, last_bus_seat INT,
    admin_id INT, airline_id INT, city VARCHAR(100),
    source_code VARCHAR(10), dest_code VARCHAR(10),
    flight_no VARCHAR(20), stops INT DEFAULT 0, seed_key VARCHAR(50),
    FOREIGN KEY (admin_id) REFERENCES Admin(admin_id),
    FOREIGN KEY (airline_id) REFERENCES Airline(airline_id),
    FOREIGN KEY (city) REFERENCES Cities(city)
);
CREATE TABLE Passenger_Profile (
    passenger_id INT PRIMARY KEY, user_id INT, flight_id INT, mobile VARCHAR(15),
    dob DATE, f_name VARCHAR(50), m_name VARCHAR(50), l_name VARCHAR(50),
    FOREIGN KEY (user_id) REFERENCES Users(user_id),
    FOREIGN KEY (flight_id) REFERENCES Flight(flight_id)
);
CREATE TABLE Feedback (
    feed_id INT PRIMARY KEY, email VARCHAR(100), q1 TEXT, q2 TEXT, q3 TEXT,
    rate INT, passenger_id INT,
    FOREIGN KEY (passenger_id) REFERENCES Passenger_Profile(passenger_id)
);
CREATE TABLE Payment (
    payment_id INT PRIMARY KEY auto_increment, card_no BIGINT, user_id INT,
    flight_id INT, expire_date DATE, amount DECIMAL(10,2), seed_key VARCHAR(50),
    FOREIGN KEY (user_id) REFERENCES Users(user_id),
    FOREIGN KEY (flight_id) REFERENCES Flight(flight_id)
);
CREATE TABLE PwdReset (
    pwd_reset_id INT PRIMARY KEY, pwd_reset_email VARCHAR(100),
    pwd_reset_selector VARCHAR(255), pwd_reset_token TEXT,
    pwd_reset_expires TIMESTAMP, user_id INT,
    FOREIGN KEY (user_id) REFERENCES Users(user_id)
);
CREATE TABLE Ticket (
    ticket_id INT PRIMARY KEY, passenger_id INT, flight_id INT, user_id INT,
    seat_no VARCHAR(10), cost DECIMAL(10,2), class VARCHAR(50),
    pnr VARCHAR(20), status VARCHAR(30) DEFAULT 'Booked',
    discount_applied INT DEFAULT 0, points_earned INT DEFAULT 0,
    points_redeemed INT DEFAULT 0, gate VARCHAR(10),
    refund_amount DECIMAL(10,2), passenger_name VARCHAR(100), seed_key VARCHAR(50),
    FOREIGN KEY (passenger_id) REFERENCES Passenger_Profile(passenger_id),
    FOREIGN KEY (flight_id) REFERENCES Flight(flight_id),
    FOREIGN KEY (user_id) REFERENCES Users(user_id)
);
CREATE TABLE Baggage (
    baggage_id INT PRIMARY KEY, passenger_id INT, weight DECIMAL(5,2),
    dimensions VARCHAR(50), ticket_id INT,
    FOREIGN KEY (passenger_id) REFERENCES Passenger_Profile(passenger_id),
    FOREIGN KEY (ticket_id) REFERENCES Ticket(ticket_id)
);
CREATE TABLE Meal (
    meal_id INT PRIMARY KEY, meal_type VARCHAR(50), meal_items TEXT, passenger_id INT,
    FOREIGN KEY (passenger_id) REFERENCES Passenger_Profile(passenger_id)
);
CREATE TABLE Staff_Flight (staff_id INT, flight_id INT,
    FOREIGN KEY (staff_id) REFERENCES Staff(staff_id),
    FOREIGN KEY (flight_id) REFERENCES Flight(flight_id));
CREATE TABLE Airport_Flight (flight_id INT, airport_id INT,
    FOREIGN KEY (flight_id) REFERENCES Flight(flight_id),
    FOREIGN KEY (airport_id) REFERENCES Airport(airport_id));
CREATE TABLE Flight_Passenger (flight_id INT, passenger_id INT,
    FOREIGN KEY (flight_id) REFERENCES Flight(flight_id),
    FOREIGN KEY (passenger_id) REFERENCES Passenger_Profile(passenger_id));
CREATE TABLE Flight_Payment (flight_id INT, payment_id INT,
    FOREIGN KEY (flight_id) REFERENCES Flight(flight_id),
    FOREIGN KEY (payment_id) REFERENCES Payment(payment_id));
CREATE TABLE Passenger_Ticket (passenger_id INT, ticket_id INT,
    FOREIGN KEY (passenger_id) REFERENCES Passenger_Profile(passenger_id),
    FOREIGN KEY (ticket_id) REFERENCES Ticket(ticket_id));

-- Seeded passwords are demo plaintext; the app migrates each to a Werkzeug
-- hash on first successful login. New/changed passwords are always hashed.
INSERT INTO Admin (admin_id, admin_name, admin_email, admin_pwd) VALUES
(1, 'Alice Johnson', 'alice@example.com', 'password123'),
(2, 'Bob Smith', 'bob@example.com', 'adminpass1'),
(3, 'Carol Adams', 'carol@example.com', 'securepwd2');

INSERT INTO Airline (airline_id, name, seats) VALUES
(1, 'IndiGo', 180),
(2, 'Air India', 168),
(3, 'Air India Express', 174),
(4, 'Akasa Air', 186),
(5, 'SpiceJet', 186);

INSERT INTO Cities (city) VALUES
('Mumbai'),
('Delhi'),
('Bengaluru'),
('Chennai'),
('Mangaluru'),
('Hyderabad'),
('Goa'),
('Kochi'),
('Pune'),
('Kolkata'),
('Ahmedabad'),
('Jaipur'),
('Lucknow'),
('Thiruvananthapuram');

INSERT INTO Airport (airport_id, name, city, country, code) VALUES
(1, 'Chhatrapati Shivaji Maharaj Intl', 'Mumbai', 'India', 'BOM'),
(2, 'Indira Gandhi Intl', 'Delhi', 'India', 'DEL'),
(3, 'Kempegowda Intl', 'Bengaluru', 'India', 'BLR'),
(4, 'Chennai Intl', 'Chennai', 'India', 'MAA'),
(5, 'Mangaluru Intl', 'Mangaluru', 'India', 'IXE'),
(6, 'Rajiv Gandhi Intl', 'Hyderabad', 'India', 'HYD'),
(7, 'Goa Intl (Dabolim)', 'Goa', 'India', 'GOI'),
(8, 'Cochin Intl', 'Kochi', 'India', 'COK'),
(9, 'Pune Airport', 'Pune', 'India', 'PNQ'),
(10, 'Netaji Subhas Chandra Bose Intl', 'Kolkata', 'India', 'CCU'),
(11, 'Sardar Vallabhbhai Patel Intl', 'Ahmedabad', 'India', 'AMD'),
(12, 'Jaipur Intl', 'Jaipur', 'India', 'JAI'),
(13, 'Chaudhary Charan Singh Intl', 'Lucknow', 'India', 'LKO'),
(14, 'Trivandrum Intl', 'Thiruvananthapuram', 'India', 'TRV');

INSERT INTO Users (user_id, username, email, password, loyalty_id) VALUES
(1, 'alice123', 'alice@example.com', 'pass123', 1),
(2, 'bob456', 'bob@example.com', 'pass456', 2),
(3, 'charliebrown', 'charlie@example.com', 'mypwd123', 3),
(4, 'davidlee', 'david@example.com', 'pwd12345', 4),
(5, 'evewilson', 'eve@example.com', 'adminpass', 5),
(6, 'frankharris', 'frank@example.com', 'userpass1', 6);

-- Tier is always derived from points: Bronze <500, Silver 500+, Gold 1000+, Platinum 1500+
INSERT INTO LoyaltyProgram (loyalty_id, user_id, points, tier_level) VALUES
(1, 1, 500, 'Silver'), (2, 2, 1000, 'Gold'), (3, 3, 250, 'Bronze'),
(4, 4, 750, 'Silver'), (5, 5, 1600, 'Platinum'), (6, 6, 120, 'Bronze');

INSERT INTO Flight (flight_id, arrival, departure, destination, source, airline, seats, duration, price, status, issue, last_seat, bus_seats, last_bus_seat, admin_id, airline_id, city, source_code, dest_code, flight_no, stops) VALUES
(1, '2024-01-01 08:20:00', '2024-01-01 06:10:00', 'Delhi', 'Mumbai', 'IndiGo', 180, 2.17, 5499.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Mumbai', 'BOM', 'DEL', '6E-101', 0),
(2, '2024-01-01 11:45:00', '2024-01-01 09:30:00', 'Mumbai', 'Delhi', 'Air India', 168, 2.25, 5999.00, 'Scheduled', NULL, 168, 12, 12, 1, 2, 'Delhi', 'DEL', 'BOM', 'AI-102', 0),
(3, '2024-01-01 08:09:00', '2024-01-01 07:05:00', 'Chennai', 'Bengaluru', 'IndiGo', 180, 1.08, 3299.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Bengaluru', 'BLR', 'MAA', '6E-103', 0),
(4, '2024-01-01 19:44:00', '2024-01-01 18:40:00', 'Bengaluru', 'Chennai', 'Akasa Air', 186, 1.08, 3499.00, 'Scheduled', NULL, 186, 12, 12, 1, 4, 'Chennai', 'MAA', 'BLR', 'QP-104', 0),
(5, '2024-01-01 09:30:00', '2024-01-01 08:20:00', 'Bengaluru', 'Mangaluru', 'IndiGo', 180, 1.17, 2899.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Mangaluru', 'IXE', 'BLR', '6E-105', 0),
(6, '2024-01-01 21:25:00', '2024-01-01 20:15:00', 'Mangaluru', 'Bengaluru', 'Air India Express', 174, 1.17, 3099.00, 'Scheduled', NULL, 174, 12, 12, 1, 3, 'Bengaluru', 'BLR', 'IXE', 'IX-106', 0),
(7, '2024-01-01 13:55:00', '2024-01-01 11:45:00', 'Hyderabad', 'Delhi', 'SpiceJet', 186, 2.17, 5199.00, 'Scheduled', NULL, 186, 12, 12, 1, 5, 'Delhi', 'DEL', 'HYD', 'SG-107', 0),
(8, '2024-01-01 09:05:00', '2024-01-01 06:55:00', 'Delhi', 'Hyderabad', 'IndiGo', 180, 2.17, 5399.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Hyderabad', 'HYD', 'DEL', '6E-108', 0),
(9, '2024-01-01 15:05:00', '2024-01-01 13:20:00', 'Bengaluru', 'Mumbai', 'Air India', 168, 1.75, 4799.00, 'Scheduled', NULL, 168, 12, 12, 1, 2, 'Mumbai', 'BOM', 'BLR', 'AI-109', 0),
(10, '2024-01-01 19:15:00', '2024-01-01 17:30:00', 'Mumbai', 'Bengaluru', 'IndiGo', 180, 1.75, 4999.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Bengaluru', 'BLR', 'BOM', '6E-110', 0),
(11, '2024-01-01 08:39:00', '2024-01-01 05:50:00', 'Bengaluru', 'Delhi', 'Akasa Air', 186, 2.83, 6499.00, 'Scheduled', NULL, 186, 12, 12, 1, 4, 'Delhi', 'DEL', 'BLR', 'QP-111', 0),
(12, '2024-01-01 23:54:00', '2024-01-01 21:05:00', 'Delhi', 'Bengaluru', 'Air India', 168, 2.83, 6799.00, 'Scheduled', NULL, 168, 12, 12, 1, 2, 'Bengaluru', 'BLR', 'DEL', 'AI-112', 0),
(13, '2024-01-01 11:20:00', '2024-01-01 10:10:00', 'Goa', 'Mumbai', 'IndiGo', 180, 1.17, 3599.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Mumbai', 'BOM', 'GOI', '6E-113', 0),
(14, '2024-01-01 20:35:00', '2024-01-01 19:25:00', 'Mumbai', 'Goa', 'SpiceJet', 186, 1.17, 3799.00, 'Scheduled', NULL, 186, 12, 12, 1, 5, 'Goa', 'GOI', 'BOM', 'SG-114', 0),
(15, '2024-01-01 07:45:00', '2024-01-01 06:30:00', 'Bengaluru', 'Kochi', 'IndiGo', 180, 1.25, 3199.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Kochi', 'COK', 'BLR', '6E-115', 0),
(16, '2024-01-01 15:20:00', '2024-01-01 14:05:00', 'Chennai', 'Hyderabad', 'Air India Express', 174, 1.25, 3399.00, 'Scheduled', NULL, 174, 12, 12, 1, 3, 'Hyderabad', 'HYD', 'MAA', 'IX-116', 0),
(17, '2024-01-01 09:49:00', '2024-01-01 07:45:00', 'Delhi', 'Pune', 'IndiGo', 180, 2.08, 5299.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Pune', 'PNQ', 'DEL', '6E-117', 0),
(18, '2024-01-01 11:20:00', '2024-01-01 08:55:00', 'Delhi', 'Kolkata', 'Air India', 168, 2.42, 5799.00, 'Scheduled', NULL, 168, 12, 12, 1, 2, 'Kolkata', 'CCU', 'DEL', 'AI-118', 0),
(19, '2024-01-01 18:45:00', '2024-01-01 16:20:00', 'Kolkata', 'Delhi', 'IndiGo', 180, 2.42, 5599.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Delhi', 'DEL', 'CCU', '6E-119', 0),
(20, '2024-01-01 10:30:00', '2024-01-01 09:15:00', 'Mumbai', 'Ahmedabad', 'Akasa Air', 186, 1.25, 2999.00, 'Scheduled', NULL, 186, 12, 12, 1, 4, 'Ahmedabad', 'AMD', 'BOM', 'QP-120', 0),
(21, '2024-01-01 14:10:00', '2024-01-01 12:40:00', 'Mumbai', 'Mangaluru', 'Air India Express', 174, 1.5, 4299.00, 'Delayed', 'Delayed due to operational reasons', 174, 12, 12, 1, 3, 'Mangaluru', 'IXE', 'BOM', 'IX-121', 0),
(22, '2024-01-01 17:05:00', '2024-01-01 15:35:00', 'Mangaluru', 'Mumbai', 'IndiGo', 180, 1.5, 4499.00, 'Cancelled', NULL, 180, 12, 12, 1, 1, 'Mumbai', 'BOM', 'IXE', '6E-122', 0),
(23, '2024-01-01 08:50:00', '2024-01-01 06:05:00', 'Delhi', 'Chennai', 'SpiceJet', 186, 2.75, 6299.00, 'Scheduled', '1 stop via Hyderabad', 186, 12, 12, 1, 5, 'Chennai', 'MAA', 'DEL', 'SG-123', 1),
(24, '2024-01-01 22:35:00', '2024-01-01 19:50:00', 'Chennai', 'Delhi', 'IndiGo', 180, 2.75, 6199.00, 'Scheduled', '1 stop via Hyderabad', 180, 12, 12, 1, 1, 'Delhi', 'DEL', 'MAA', '6E-124', 1),
(25, '2024-01-01 20:55:00', '2024-01-01 18:45:00', 'Delhi', 'Mumbai', 'Air India', 168, 2.17, 5799.00, 'Scheduled', NULL, 168, 12, 12, 1, 2, 'Mumbai', 'BOM', 'DEL', 'AI-125', 0),
(26, '2024-01-01 20:14:00', '2024-01-01 19:10:00', 'Chennai', 'Bengaluru', 'Akasa Air', 186, 1.08, 3199.00, 'Scheduled', NULL, 186, 12, 12, 1, 4, 'Bengaluru', 'BLR', 'MAA', 'QP-126', 0),
(27, '2024-01-01 07:55:00', '2024-01-01 06:45:00', 'Bengaluru', 'Mangaluru', 'Air India Express', 174, 1.17, 2699.00, 'Scheduled', NULL, 174, 12, 12, 1, 3, 'Mangaluru', 'IXE', 'BLR', 'IX-127', 0),
(28, '2024-01-01 20:15:00', '2024-01-01 18:05:00', 'Hyderabad', 'Delhi', 'IndiGo', 180, 2.17, 5599.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Delhi', 'DEL', 'HYD', '6E-128', 0),
(29, '2024-01-01 09:05:00', '2024-01-01 07:20:00', 'Bengaluru', 'Mumbai', 'IndiGo', 180, 1.75, 4599.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Mumbai', 'BOM', 'BLR', '6E-129', 0),
(30, '2024-01-01 22:55:00', '2024-01-01 20:40:00', 'Mumbai', 'Delhi', 'IndiGo', 180, 2.25, 5699.00, 'Scheduled', NULL, 180, 12, 12, 1, 1, 'Delhi', 'DEL', 'BOM', '6E-130', 0);

INSERT INTO Passenger_Profile (passenger_id, user_id, flight_id, mobile, dob, f_name, m_name, l_name) VALUES
(1, 1, 1, NULL, '1990-05-15', 'Alice', 'Marie', 'Brown'),
(2, 2, 3, NULL, '1985-08-20', 'Bob', 'John', 'Smith'),
(3, 3, 9, NULL, '1988-05-25', 'Charlie', 'E.', 'Davis'),
(4, 4, 7, NULL, '1993-06-30', 'David', 'F.', 'Miller'),
(5, 5, 11, NULL, '1996-07-05', 'Eve', 'G.', 'Wilson'),
(6, 6, 13, NULL, '1991-08-15', 'Frank', 'H.', 'Harris');

INSERT INTO Ticket (ticket_id, passenger_id, flight_id, user_id, seat_no, cost, class, pnr, status, discount_applied, points_earned, points_redeemed, passenger_name) VALUES
(1, 1, 1, 1, '12A', 5499.00, 'Economy', 'SB1001', 'Booked', 0, 54, 0, 'Alice Brown'),
(2, 1, 5, 1, '14C', 2899.00, 'Economy', 'SB1002', 'Booked', 0, 28, 0, 'Alice Brown'),
(3, 2, 3, 2, '2A', 7258.00, 'Business', 'SB1003', 'Booked', 0, 72, 0, 'Bob Smith'),
(4, 3, 9, 3, '18F', 4799.00, 'Economy', 'SB1004', 'Booked', 0, 47, 0, 'Charlie Davis');

INSERT INTO Staff (staff_id, name, position) VALUES
(1, 'Emily Davis', 'Pilot'), (2, 'Michael Lee', 'Cabin Crew'),
(3, 'Paul Adams', 'Cabin Crew'), (4, 'Nina Smith', 'Cabin Crew'),
(5, 'Ethan Brown', 'Ground Staff'), (6, 'Laura Green', 'Manager'),
(7, 'James White', 'Technician'), (8, 'Emma Taylor', 'Cabin Crew'),
(9, 'Michael Johnson', 'Cabin Crew'), (10, 'Sophia Martin', 'Pilot');

INSERT INTO Staff_Flight VALUES (1, 1), (2, 3);
INSERT INTO Airport_Flight VALUES (1, 1), (3, 3);
INSERT INTO Flight_Passenger VALUES (1, 1), (3, 2);
INSERT INTO Passenger_Ticket VALUES (1, 1), (2, 3);
INSERT INTO Feedback (feed_id, email, q1, q2, q3, rate, passenger_id) VALUES
(1, 'alice@example.com', 'Great service', 'Comfortable seats', 'On-time', 5, 1),
(2, 'bob@example.com', 'Smooth check-in', 'Good legroom', 'On-time', 4, 2);
