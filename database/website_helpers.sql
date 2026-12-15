/* =====================================================================================
   Extra read-only helpers for the website
   Run AFTER the given Milestone 2 database script and seed_data.sql.
   These are read-only helpers for listing data on pages; no business logic.
   ===================================================================================== */
-- Select your database in the toolbar, or uncomment and edit the next line:
-- USE LocalDeliveryMarketplace_Team_00;
GO

-- Product categories that can be browsed right now (category chips on the customer pages)
CREATE OR ALTER VIEW t98_ProductCategories
AS
SELECT p.category, COUNT(DISTINCT p.business_id) AS business_count
FROM Product p
JOIN Business b ON b.business_id = p.business_id
WHERE p.is_available = 1 AND b.status = 'Active'
GROUP BY p.category;
GO

-- Days that have orders (quick picks on the admin Daily revenue page)
CREATE OR ALTER VIEW t98_OrderDays
AS
SELECT CAST(order_date AS DATE) AS order_day, COUNT(*) AS number_of_orders
FROM Orders
GROUP BY CAST(order_date AS DATE);
GO

-- Active businesses in the zone of the customer's active address (customer home page)
CREATE OR ALTER FUNCTION t98_ZoneBusinesses (@customer_id INT)
RETURNS TABLE
AS
RETURN
(
    SELECT b.business_id,
           b.name AS business_name,
           b.description,
           CASE WHEN r.business_id IS NOT NULL THEN 'Restaurant' ELSE 'Pharmacy' END AS business_type,
           r.cuisine_type,
           r.food_category,
           ph.pharmacy_type,
           b.expected_delivery_time,
           dbo.h_IsBusinessOpen(b.opening_hour, b.closing_hour, CAST(GETDATE() AS TIME)) AS is_open_now
    FROM Business b
    JOIN Address a ON a.customer_id = @customer_id AND a.is_active = 1 AND a.zone_id = b.zone_id
    LEFT JOIN Restaurant r ON r.business_id = b.business_id
    LEFT JOIN Pharmacy ph ON ph.business_id = b.business_id
    WHERE b.status = 'Active'
);
GO

-- Which business sells each product (to link favourites and recommendations to the business page)
CREATE OR ALTER VIEW t98_ProductBusiness
AS
SELECT product_id, business_id FROM Product;
GO

-- Display name of the signed-in user (shown in the header of every page)
CREATE OR ALTER FUNCTION t98_UserName (@user_id INT)
RETURNS VARCHAR(100)
AS
BEGIN
    RETURN (SELECT first_name + ' ' + last_name FROM Users WHERE user_id = @user_id);
END;
GO

-- Businesses the customer marked as favourite (My_Favorites lists products only)
CREATE OR ALTER FUNCTION t98_MyFavoriteBusinesses (@customer_id INT)
RETURNS TABLE
AS
RETURN
(
    SELECT b.business_id, b.name AS business_name, z.zone_name, b.status
    FROM Favorite_Business fb
    JOIN Business b ON b.business_id = fb.business_id
    JOIN Zone z ON z.zone_id = b.zone_id
    WHERE fb.customer_id = @customer_id
);
GO
