"""One module per kind of user."""
from . import admin, auth, customer, partner, rider

BLUEPRINTS = (auth.bp, admin.bp, partner.bp, rider.bp, customer.bp)
