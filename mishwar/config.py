"""Settings, all read from environment variables (listed in the README)."""
import os
import secrets

# SQL Server instance. ".\SQLEXPRESS" = SQL Server Express on this computer.
DB_SERVER = os.environ.get("DB_SERVER", r".\SQLEXPRESS")
DB_NAME = os.environ.get("DB_NAME", "LocalDeliveryMarketplace_Team_00")

# Leave both empty to sign in with Windows authentication.
DB_USER = os.environ.get("DB_USER", "")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")

# Empty = pick the best ODBC driver installed.
DB_DRIVER = os.environ.get("DB_DRIVER", "")

# Signs the session cookie. Without one, a random key is made at every start,
# so people are signed out when the app restarts.
SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

# Set to 1 when the site is served over HTTPS, so the cookie never travels over HTTP.
HTTPS_ONLY = os.environ.get("HTTPS_ONLY", "0") == "1"
