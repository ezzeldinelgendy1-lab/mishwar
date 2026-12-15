/* ==========================================================================
   Accounts and admin governance
   Written by Ezzeldin Elgendy for Milestone 2 of the project.

   Registration, login checks, password change, admin management, business
   approval, vouchers, and blacklisting with refunds.

   Every procedure returns 0 on success or a negative code for one reason:
     -1 invalid input   -2 duplicate   -3 not allowed   -4 wrong status

   The passwords are stored as plain text because the course schema fixes the
   column that way. A real system must store salted hashes instead.
   ========================================================================== */

-- Helper: shared validation for every registration. Returns 0, -1 (invalid) or -2 (duplicate).
CREATE FUNCTION Validate_Registration_Input
(
    @first_name VARCHAR(30),
    @last_name  VARCHAR(30),
    @username   VARCHAR(30),
    @password   VARCHAR(30),
    @email      VARCHAR(100),
    @phone      CHAR(11),
    @dob        DATE
)
RETURNS INT
AS
BEGIN

    IF @first_name IS NULL OR @first_name = '' RETURN -1;
    IF @last_name  IS NULL OR @last_name  = '' RETURN -1;
    IF @username   IS NULL OR @username   = '' RETURN -1;
    IF @password   IS NULL OR @password   = '' RETURN -1;
    IF @email      IS NULL OR @email      = '' RETURN -1;

    IF @email NOT LIKE '%_@_%._%' RETURN -1;

    IF @phone IS NULL RETURN -1;
    IF LEN(@phone) <> 11 RETURN -1;
    IF @phone LIKE '%[^0-9]%' RETURN -1;

    IF @dob IS NOT NULL AND @dob > GETDATE() RETURN -1;

    IF EXISTS (SELECT 1 FROM Users WHERE username = @username) RETURN -2;
    IF EXISTS (SELECT 1 FROM Users WHERE email = @email)       RETURN -2;

    RETURN 0;
END;
GO

-- Customer_Register
CREATE PROCEDURE Customer_Register
    @first_name  VARCHAR(30),
    @middle_name VARCHAR(30),
    @last_name   VARCHAR(30),
    @username    VARCHAR(30),
    @password    VARCHAR(30),
    @email       VARCHAR(100),
    @phone       CHAR(11),
    @dob         DATE
AS
BEGIN

    DECLARE @code INT;
    SET @code = dbo.Validate_Registration_Input(@first_name, @last_name, @username,
                                                @password, @email, @phone, @dob);
    IF @code <> 0 RETURN @code;

    DECLARE @new_id INT;
    BEGIN TRY
        BEGIN TRANSACTION;

            INSERT INTO Users (first_name, middle_name, last_name, username,
                               password, email, dob, account_status)
            VALUES (@first_name, @middle_name, @last_name, @username,
                    @password, @email, @dob, 'Active');

            SELECT @new_id = user_id FROM Users WHERE username = @username;

            INSERT INTO User_Phone (user_id, phone) VALUES (@new_id, @phone);

            INSERT INTO Customer (customer_id, wallet_balance) VALUES (@new_id, 0);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        ROLLBACK TRANSACTION;
        RETURN -1;
    END CATCH

    RETURN 0;
END;
GO

-- Partner_Register
CREATE PROCEDURE Partner_Register
    @first_name  VARCHAR(30),
    @middle_name VARCHAR(30),
    @last_name   VARCHAR(30),
    @username    VARCHAR(30),
    @password    VARCHAR(30),
    @email       VARCHAR(100),
    @phone       CHAR(11),
    @dob         DATE
AS
BEGIN
    DECLARE @code INT;
    SET @code = dbo.Validate_Registration_Input(@first_name, @last_name, @username,
                                                @password, @email, @phone, @dob);
    IF @code <> 0 RETURN @code;

    DECLARE @new_id INT;
    BEGIN TRY
        BEGIN TRANSACTION;

            INSERT INTO Users (first_name, middle_name, last_name, username,
                               password, email, dob, account_status)
            VALUES (@first_name, @middle_name, @last_name, @username,
                    @password, @email, @dob, 'Active');

            SELECT @new_id = user_id FROM Users WHERE username = @username;

            INSERT INTO User_Phone (user_id, phone) VALUES (@new_id, @phone);

            INSERT INTO Partner (partner_id) VALUES (@new_id);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        ROLLBACK TRANSACTION;
        RETURN -1;
    END CATCH

    RETURN 0;
END;
GO

-- Rider_Register
CREATE PROCEDURE Rider_Register
    @first_name   VARCHAR(30),
    @middle_name  VARCHAR(30),
    @last_name    VARCHAR(30),
    @username     VARCHAR(30),
    @password     VARCHAR(30),
    @email        VARCHAR(100),
    @phone        CHAR(11),
    @dob          DATE,
    @vehicle_type VARCHAR(30),
    @plate_no     VARCHAR(15),
    @license_no   VARCHAR(20),
    @zone_id      INT
AS
BEGIN

    DECLARE @code INT;
    SET @code = dbo.Validate_Registration_Input(@first_name, @last_name, @username,
                                                @password, @email, @phone, @dob);
    IF @code <> 0 RETURN @code;

    IF @vehicle_type IS NULL OR @vehicle_type = '' RETURN -1;
    IF @plate_no     IS NULL OR @plate_no     = '' RETURN -1;
    IF @license_no   IS NULL OR @license_no   = '' RETURN -1;
    IF @zone_id IS NULL RETURN -1;
    IF NOT EXISTS (SELECT 1 FROM Zone WHERE zone_id = @zone_id) RETURN -1;

    IF EXISTS (SELECT 1 FROM Rider WHERE plate_no   = @plate_no)   RETURN -2;
    IF EXISTS (SELECT 1 FROM Rider WHERE license_no = @license_no) RETURN -2;

    DECLARE @new_id INT;
    BEGIN TRY
        BEGIN TRANSACTION;

            INSERT INTO Users (first_name, middle_name, last_name, username,
                               password, email, dob, account_status)
            VALUES (@first_name, @middle_name, @last_name, @username,
                    @password, @email, @dob, 'Active');

            SELECT @new_id = user_id FROM Users WHERE username = @username;

            INSERT INTO User_Phone (user_id, phone) VALUES (@new_id, @phone);

            INSERT INTO Rider (rider_id, vehicle_type, plate_no, license_no,
                               is_available, zone_id)
            VALUES (@new_id, @vehicle_type, @plate_no, @license_no, 1, @zone_id);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        ROLLBACK TRANSACTION;
        RETURN -1;
    END CATCH

    RETURN 0;
END;
GO

-- CustomerLoginValidation
CREATE FUNCTION CustomerLoginValidation
(
    @username VARCHAR(30),
    @password VARCHAR(30)
)
RETURNS BIT
AS
BEGIN
    IF @username IS NULL OR @password IS NULL RETURN 0;

    IF EXISTS (SELECT 1
               FROM Users U
               INNER JOIN Customer C ON U.user_id = C.customer_id
               WHERE U.username = @username
                 AND U.password = @password
                 AND U.account_status = 'Active')
        RETURN 1;

    RETURN 0;
END;
GO

-- PartnerLoginValidation
CREATE FUNCTION PartnerLoginValidation
(
    @username VARCHAR(30),
    @password VARCHAR(30)
)
RETURNS BIT
AS
BEGIN
    IF @username IS NULL OR @password IS NULL RETURN 0;

    IF EXISTS (SELECT 1
               FROM Users U
               INNER JOIN Partner P ON U.user_id = P.partner_id
               WHERE U.username = @username
                 AND U.password = @password
                 AND U.account_status = 'Active')
        RETURN 1;

    RETURN 0;
END;
GO

-- RiderLoginValidation
CREATE FUNCTION RiderLoginValidation
(
    @username VARCHAR(30),
    @password VARCHAR(30)
)
RETURNS BIT
AS
BEGIN
    IF @username IS NULL OR @password IS NULL RETURN 0;

    IF EXISTS (SELECT 1
               FROM Users U
               INNER JOIN Rider R ON U.user_id = R.rider_id
               WHERE U.username = @username
                 AND U.password = @password
                 AND U.account_status = 'Active')
        RETURN 1;

    RETURN 0;
END;
GO

-- AdminLoginValidation
CREATE FUNCTION AdminLoginValidation
(
    @username VARCHAR(30),
    @password VARCHAR(30)
)
RETURNS BIT
AS
BEGIN
    IF @username IS NULL OR @password IS NULL RETURN 0;

    IF EXISTS (SELECT 1
               FROM Users U
               INNER JOIN Admin A ON U.user_id = A.admin_id
               WHERE U.username = @username
                 AND U.password = @password
                 AND U.account_status = 'Active')
        RETURN 1;

    RETURN 0;
END;
GO

-- Change_Password
CREATE PROCEDURE Change_Password
    @user_id             INT,
    @old_password        VARCHAR(30),
    @new_password        VARCHAR(30),
    @new_password_repeat VARCHAR(30),
    @success             BIT OUTPUT
AS
BEGIN
    SET @success = 0;

    IF @user_id IS NULL RETURN -1;
    IF @old_password IS NULL OR @old_password = '' RETURN -1;
    IF @new_password IS NULL OR @new_password = '' RETURN -1;
    IF @new_password_repeat IS NULL OR @new_password_repeat = '' RETURN -1;

    IF NOT EXISTS (SELECT 1 FROM Users WHERE user_id = @user_id) RETURN -1;

    IF EXISTS (SELECT 1 FROM Users
               WHERE user_id = @user_id AND account_status = 'Blacklisted')
        RETURN -3;

    IF NOT EXISTS (SELECT 1 FROM Users
                   WHERE user_id = @user_id AND password = @old_password)
        RETURN -1;

    IF @new_password <> @new_password_repeat RETURN -1;

    IF @new_password = @old_password RETURN -2;

    UPDATE Users
    SET password = @new_password
    WHERE user_id = @user_id;

    SET @success = 1;
    RETURN 0;
END;
GO

-- Create_Admin
CREATE PROCEDURE Create_Admin
    @first_name     VARCHAR(30),
    @middle_name    VARCHAR(30),
    @last_name      VARCHAR(30),
    @username       VARCHAR(30),
    @password       VARCHAR(30),
    @email          VARCHAR(100),
    @phone          CHAR(11),
    @dob            DATE,
    @role           VARCHAR(20),
    @zone_id        INT,
    @super_admin_id INT
AS
BEGIN

    IF @super_admin_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Admin
                   WHERE admin_id = @super_admin_id AND role = 'Super Admin')
        RETURN -3;

    IF @role IS NULL SET @role = 'Super Admin';

    IF @role <> 'Super Admin' AND @role <> 'Zone Admin' RETURN -1;

    IF @role = 'Super Admin' AND @zone_id IS NOT NULL RETURN -1;
    IF @role = 'Zone Admin' AND @zone_id IS NULL RETURN -1;
    IF @role = 'Zone Admin'
       AND NOT EXISTS (SELECT 1 FROM Zone WHERE zone_id = @zone_id)
        RETURN -1;

    DECLARE @code INT;
    SET @code = dbo.Validate_Registration_Input(@first_name, @last_name, @username,
                                                @password, @email, @phone, @dob);
    IF @code <> 0 RETURN @code;

    DECLARE @new_id INT;
    BEGIN TRY
        BEGIN TRANSACTION;

            INSERT INTO Users (first_name, middle_name, last_name, username,
                               password, email, dob, account_status)
            VALUES (@first_name, @middle_name, @last_name, @username,
                    @password, @email, @dob, 'Active');

            SELECT @new_id = user_id FROM Users WHERE username = @username;

            INSERT INTO User_Phone (user_id, phone) VALUES (@new_id, @phone);

            INSERT INTO Admin (admin_id, role, zone_id)
            VALUES (@new_id, @role, @zone_id);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        ROLLBACK TRANSACTION;
        RETURN -1;
    END CATCH

    RETURN 0;
END;
GO

-- Approve_Business
CREATE PROCEDURE Approve_Business
    @business_id INT,
    @admin_id    INT
AS
BEGIN

    IF @admin_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Admin WHERE admin_id = @admin_id) RETURN -3;

    IF @business_id IS NULL RETURN -1;
    IF NOT EXISTS (SELECT 1 FROM Business WHERE business_id = @business_id) RETURN -1;

    IF EXISTS (SELECT 1 FROM Admin A, Business B
               WHERE A.admin_id = @admin_id
                 AND B.business_id = @business_id
                 AND A.role = 'Zone Admin'
                 AND A.zone_id <> B.zone_id)
        RETURN -3;

    IF NOT EXISTS (SELECT 1 FROM Business
                   WHERE business_id = @business_id AND status = 'Pending')
        RETURN -4;

    UPDATE Business
    SET status = 'Active'
    WHERE business_id = @business_id;

    RETURN 0;
END;
GO

-- Reject_Business
CREATE PROCEDURE Reject_Business
    @business_id INT,
    @admin_id    INT
AS
BEGIN
    IF @admin_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Admin WHERE admin_id = @admin_id) RETURN -3;

    IF @business_id IS NULL RETURN -1;
    IF NOT EXISTS (SELECT 1 FROM Business WHERE business_id = @business_id) RETURN -1;

    IF EXISTS (SELECT 1 FROM Admin A, Business B
               WHERE A.admin_id = @admin_id
                 AND B.business_id = @business_id
                 AND A.role = 'Zone Admin'
                 AND A.zone_id <> B.zone_id)
        RETURN -3;

    IF NOT EXISTS (SELECT 1 FROM Business
                   WHERE business_id = @business_id AND status = 'Pending')
        RETURN -4;

    UPDATE Business
    SET status = 'Rejected'
    WHERE business_id = @business_id;

    RETURN 0;
END;
GO

-- Assign_Admin_Zone
CREATE PROCEDURE Assign_Admin_Zone
    @admin_id       INT,
    @zone_id        INT,
    @super_admin_id INT
AS
BEGIN

    IF @super_admin_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Admin
                   WHERE admin_id = @super_admin_id AND role = 'Super Admin')
        RETURN -3;

    IF @admin_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Admin
                   WHERE admin_id = @admin_id AND role = 'Zone Admin')
        RETURN -3;

    IF @zone_id IS NULL RETURN -1;
    IF NOT EXISTS (SELECT 1 FROM Zone WHERE zone_id = @zone_id) RETURN -1;

    IF EXISTS (SELECT 1 FROM Admin
               WHERE admin_id = @admin_id AND zone_id = @zone_id)
        RETURN -2;

    UPDATE Admin
    SET zone_id = @zone_id
    WHERE admin_id = @admin_id;

    RETURN 0;
END;
GO

-- ActiveVouchers
CREATE VIEW ActiveVouchers
AS
SELECT voucher_id, promo_code, customer_id, is_percentage, amount, expiry_date
FROM Voucher
WHERE status = 'Unused'
  AND expiry_date >= CAST(GETDATE() AS DATE);
GO

-- Issue_Voucher
CREATE PROCEDURE Issue_Voucher
    @customer_id   INT,
    @promo_code    VARCHAR(30),
    @is_percentage BIT,
    @amount        DECIMAL(10,2),
    @expiry_date   DATE,
    @admin_id      INT
AS
BEGIN

    IF @admin_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Admin WHERE admin_id = @admin_id) RETURN -3;

    IF @customer_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Customer WHERE customer_id = @customer_id) RETURN -3;
    IF EXISTS (SELECT 1 FROM Users
               WHERE user_id = @customer_id AND account_status = 'Blacklisted')
        RETURN -3;

    IF @promo_code IS NULL OR @promo_code = '' RETURN -1;
    IF @is_percentage IS NULL RETURN -1;
    IF @amount IS NULL OR @amount <= 0 RETURN -1;
    IF @is_percentage = 1 AND @amount > 100 RETURN -1;
    IF @expiry_date IS NULL RETURN -1;
    IF @expiry_date < CAST(GETDATE() AS DATE) RETURN -1;

    IF EXISTS (SELECT 1 FROM Voucher WHERE promo_code = @promo_code) RETURN -2;

    INSERT INTO Voucher (promo_code, is_percentage, amount, expiry_date, status, customer_id)
    VALUES (@promo_code, @is_percentage, @amount, @expiry_date, 'Unused', @customer_id);

    RETURN 0;
END;
GO

-- Helper: 1 if an order can still be cancelled (no part of it was picked up).
CREATE FUNCTION Is_Order_Cancellable
(
    @order_id INT
)
RETURNS BIT
AS
BEGIN
    IF NOT EXISTS (SELECT 1 FROM Orders
                   WHERE order_id = @order_id AND status <> 'Cancelled')
        RETURN 0;

    IF EXISTS (SELECT 1 FROM SubOrder
               WHERE order_id = @order_id
                 AND (status = 'Picked Up' OR status = 'Delivered'))
        RETURN 0;

    RETURN 1;
END;
GO

-- Blacklist_Customer
CREATE PROCEDURE Blacklist_Customer
    @customer_id INT,
    @admin_id    INT,
    @reason      VARCHAR(255)
AS
BEGIN
    IF @admin_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Admin WHERE admin_id = @admin_id) RETURN -3;

    IF @customer_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Customer WHERE customer_id = @customer_id) RETURN -3;

    IF EXISTS (SELECT 1 FROM Admin
               WHERE admin_id = @admin_id AND role = 'Zone Admin')
       AND NOT EXISTS (SELECT 1 FROM Address D, Admin A
                       WHERE D.customer_id = @customer_id
                         AND A.admin_id = @admin_id
                         AND D.zone_id = A.zone_id)
        RETURN -3;

    IF @reason IS NULL OR @reason = '' RETURN -1;

    IF EXISTS (SELECT 1 FROM Users
               WHERE user_id = @customer_id AND account_status = 'Blacklisted')
        RETURN -4;

    DECLARE @wallet_refund DECIMAL(10,2);
    SELECT @wallet_refund = SUM(P.amount - P.refunded_amount)
    FROM Payment P, Orders O, Cart C
    WHERE P.order_id = O.order_id
      AND O.cart_id = C.cart_id
      AND C.customer_id = @customer_id
      AND P.method <> 'Cash'
      AND dbo.Is_Order_Cancellable(O.order_id) = 1;
    IF @wallet_refund IS NULL SET @wallet_refund = 0;

    BEGIN TRY
        BEGIN TRANSACTION;

            UPDATE Customer
            SET wallet_balance = wallet_balance + @wallet_refund
            WHERE customer_id = @customer_id;

            UPDATE Payment
            SET refunded_amount = amount
            WHERE order_id IN (SELECT O.order_id
                               FROM Orders O, Cart C
                               WHERE O.cart_id = C.cart_id
                                 AND C.customer_id = @customer_id
                                 AND dbo.Is_Order_Cancellable(O.order_id) = 1);

            UPDATE Voucher
            SET status = 'Unused'
            WHERE voucher_id IN (SELECT O.voucher_id
                                 FROM Orders O, Cart C
                                 WHERE O.cart_id = C.cart_id
                                   AND C.customer_id = @customer_id
                                   AND O.voucher_id IS NOT NULL
                                   AND dbo.Is_Order_Cancellable(O.order_id) = 1);

            UPDATE Orders
            SET voucher_id = NULL
            WHERE voucher_id IS NOT NULL
              AND cart_id IN (SELECT cart_id FROM Cart WHERE customer_id = @customer_id)
              AND dbo.Is_Order_Cancellable(order_id) = 1;

            UPDATE SubOrder
            SET status = 'Cancelled'
            WHERE (status = 'Placed' OR status = 'Assigned')
              AND order_id IN (SELECT O.order_id
                               FROM Orders O, Cart C
                               WHERE O.cart_id = C.cart_id
                                 AND C.customer_id = @customer_id
                                 AND dbo.Is_Order_Cancellable(O.order_id) = 1);

            UPDATE Orders
            SET status = 'Cancelled'
            WHERE cart_id IN (SELECT cart_id FROM Cart WHERE customer_id = @customer_id)
              AND dbo.Is_Order_Cancellable(order_id) = 1;

            UPDATE Orders
            SET voucher_id = NULL
            WHERE voucher_id IN (SELECT voucher_id FROM Voucher
                                 WHERE customer_id = @customer_id AND status = 'Unused');

            DELETE FROM Voucher
            WHERE customer_id = @customer_id AND status = 'Unused';

            UPDATE Users
            SET account_status = 'Blacklisted'
            WHERE user_id = @customer_id;

            INSERT INTO Blacklist (customer_id, admin_id, reason)
            VALUES (@customer_id, @admin_id, @reason);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        ROLLBACK TRANSACTION;
        RETURN -1;
    END CATCH

    RETURN 0;
END;
GO

-- Lift_Customer_Blacklist
CREATE PROCEDURE Lift_Customer_Blacklist
    @customer_id INT,
    @admin_id    INT
AS
BEGIN
    IF @admin_id IS NULL RETURN -3;
    IF NOT EXISTS (SELECT 1 FROM Admin WHERE admin_id = @admin_id) RETURN -3;

    IF @customer_id IS NULL RETURN -1;

    IF NOT EXISTS (SELECT 1 FROM Blacklist WHERE customer_id = @customer_id)
        RETURN -4;

    IF NOT EXISTS (SELECT 1 FROM Blacklist
                   WHERE customer_id = @customer_id AND admin_id = @admin_id)
        RETURN -3;

    BEGIN TRY
        BEGIN TRANSACTION;

            DELETE FROM Blacklist WHERE customer_id = @customer_id;

            UPDATE Users
            SET account_status = 'Active'
            WHERE user_id = @customer_id;

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        ROLLBACK TRANSACTION;
        RETURN -1;
    END CATCH

    RETURN 0;
END;
GO
