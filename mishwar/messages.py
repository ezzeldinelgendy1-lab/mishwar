"""
Turns a Milestone 2 return code into a message a person can act on (Table 3.1).

Each entry is (what happened, how to fix it). For 0 the second part is optional.
Keys can be a plain code, or (code, variant) when the same code means different
things in different situations (e.g. -7 for Wallet vs Card at checkout).
Values may use {placeholders} filled from the context passed by the route.
"""
from collections import defaultdict

from .db import DB_ERROR

GENERIC = {
    -1: ("Some of the details are missing or not valid.", "Check the highlighted fields and try again."),
    -2: ("This already exists.", "Use a different value."),
    -3: ("You are not allowed to do this.", "Sign in with an account that has access, or contact support."),
    -4: ("This can't be done in the record's current state.", "Refresh the page to see the latest status."),
    -5: ("This doesn't deliver to your active address.", "Change your active address or choose another business."),
    -6: ("That is above the allowed limit.", "Lower the amount and try again."),
    -7: ("The payment can't be made.", "Choose another payment method."),
    -8: ("No rider is available right now.", "Try again in a few minutes."),
    -9: ("There is nothing to process.", "Add something first, then try again."),
    DB_ERROR: ("We couldn't save this because some values don't fit the rules.",
               "Nothing was changed. Review your inputs (lengths, numbers, dates) and try again."),
}

M = {
    # ---------------------------------------------------------------- accounts
    "Register": {
        0: ("Welcome aboard, {name}. Your {role} account is ready.", "Sign in below with your username and password."),
        -1: ("Some account details are missing or not valid.",
             "Fill in first name, last name, username, password and email. The phone must be exactly 11 digits and the birth date cannot be in the future."),
        -2: ("That username or email is already registered.", "Choose another username, or use a different email address."),
    },
    "Rider_Register": {
        0: ("Welcome aboard, {name}. Your rider account is ready.", "Sign in below and switch yourself on shift."),
        -1: ("Some rider details are missing or not valid.",
             "Fill in every required field, pick your zone, use an 11-digit phone and a birth date in the past."),
        -2: ("That username, email, plate number or licence number is already registered.",
             "Check your plate and licence numbers, or choose another username or email."),
    },
    "Create_Admin": {
        0: ("{name} is now a {role}.", "They can sign in with the username {username}."),
        -1: ("The admin's details don't fit together.",
             "A Zone Admin needs a zone; a Super Admin has no zone. Also check the phone (11 digits) and birth date."),
        -2: ("That username or email is already taken.", "Choose another username or email for the new admin."),
        -3: ("Only a Super Admin can create admins.", "Ask a Super Admin to create this account."),
    },
    # ---------------------------------------------------------------- governance
    "Approve_Business": {
        0: ("{business} is approved and now live for customers.", ""),
        -1: ("We couldn't find that business.", "Refresh the list; it may have been removed."),
        -3: ("{business} is outside your zone.", "Only the Zone Admin of its zone or a Super Admin can decide on it."),
        -4: ("{business} is no longer waiting for approval.", "Another admin already decided. Refresh the list."),
    },
    "Reject_Business": {
        0: ("{business} was rejected.", "The partner can correct the details and register it again."),
        -1: ("We couldn't find that business.", "Refresh the list; it may have been removed."),
        -3: ("{business} is outside your zone.", "Only the Zone Admin of its zone or a Super Admin can decide on it."),
        -4: ("{business} is no longer waiting for approval.", "Another admin already decided. Refresh the list."),
    },
    "Suspend_Business": {
        0: ("{business} is suspended.", "Its products are hidden and its open orders were cancelled and refunded."),
        -1: ("A suspension needs a reason.", "Write why the business is being suspended, then confirm again."),
        -3: ("{business} is outside your zone.", "Only the Zone Admin of its zone or a Super Admin can suspend it."),
        -4: ("Only an Active business can be suspended.", "{business} is not Active right now. Refresh to see its status."),
    },
    "Reinstate_Business": {
        0: ("{business} is active again.", "The partner can now switch its products back on."),
        -1: ("We couldn't find that business.", "Refresh the list and try again."),
        -3: ("Only a Super Admin can reinstate a business.", "Ask a Super Admin to reinstate it."),
        -4: ("{business} is not suspended.", "Only a Suspended business can be reinstated."),
    },
    "Create_Zone": {
        0: ("{zone} was added with a delivery fee of EGP {fee}.", ""),
        -1: ("A zone needs a name and a fee of 0 or more.", "Enter a name and a non-negative delivery fee."),
        -2: ("A zone called {zone} already exists.", "Choose another name, or change the existing zone's fee."),
        -3: ("Only a Super Admin can create zones.", "Ask a Super Admin to add this zone."),
    },
    "Update_Zone_Fee": {
        0: ("{zone}'s delivery fee is now EGP {fee}.", "New orders in this zone use the new fee."),
        -1: ("The fee must be 0 or more.", "Enter a non-negative amount."),
        -3: ("Only a Super Admin can change fees.", "Ask a Super Admin to change this fee."),
    },
    "Assign_Admin_Zone": {
        0: ("{name} now manages {zone}.", ""),
        -1: ("Only a Zone Admin can be moved to a zone.", "Pick a Zone Admin (not a Super Admin) and an existing zone."),
        -3: ("Only a Super Admin can move admins.", "Ask a Super Admin to do this."),
    },
    "Issue_Voucher": {
        0: ("The voucher {code} was issued to {customer}.", "They will see it at checkout until {expiry}."),
        -1: ("The voucher details are not valid.",
             "Enter a code, an amount above 0 (a percentage must be 1 to 100) and an expiry date from today on."),
        -2: ("The promo code {code} already exists.", "Choose another code."),
        -3: ("{customer} is blacklisted, so they can't receive vouchers.", "Lift the blacklist first if this was a mistake."),
    },
    "Blacklist_Customer": {
        0: ("{customer} is blacklisted.", "Their open orders were cancelled and refunded, and their unused vouchers removed."),
        -1: ("A blacklist needs a reason.", "Write why this customer is being blacklisted."),
        -3: ("{customer} doesn't live in your zone.", "Only a Super Admin or the Zone Admin of their zone can blacklist them."),
        -4: ("{customer} is already blacklisted.", "No change was needed."),
    },
    "Lift_Customer_Blacklist": {
        0: ("{customer} can order again.", "Their account is active."),
        -3: ("Another admin set this blacklist.", "Only {owner} can lift it."),
        -4: ("{customer} is not blacklisted.", "Refresh the list to see the latest status."),
    },
    # ---------------------------------------------------------------- partner
    "Register_Business": {
        0: ("{business} was sent for approval.", "An admin of its zone will review it; you'll see the status here."),
        -1: ("Some business details are missing or not valid.",
             "Fill in the name, zone, hours and a delivery time above 0. Restaurants need a cuisine and a food category; pharmacies need a type. The phone must be 11 digits."),
        -2: ("You already have a business on Mishwar.", "Each partner has one business. You can register again only if it was rejected."),
        -3: ("Only partners can register a business.", "Sign in with your partner account."),
    },
    "Update_Business_Info": {
        0: ("Your business details were updated.", ""),
        -1: ("The phone number is not valid.", "Use exactly 11 digits, for example 01012345678."),
        -2: ("This phone number is already listed for your business.", "Enter a different number."),
    },
    "Upsert_Product": {
        0: ("{product} was saved.", ""),
        -1: ("Some product details are missing or not valid.",
             "Fill in a name, category and a price above 0. If the product has a discount, the price must stay at least double the discount."),
        -3: ("This product belongs to another business.", "You can only edit your own products."),
        -4: ("Your business is suspended, so products can't be changed.", "Wait for an admin to reinstate it."),
    },
    "Toggle_Product_Status": {
        (0, "on"): ("{product} is back on the menu.", ""),
        (0, "off"): ("{product} is hidden from customers.", "Switch it back on any time."),
        -1: ("We couldn't find that product.", "Refresh the page and try again."),
        -4: ("Your business is suspended, so products can't be switched on.", "Wait for an admin to reinstate it."),
    },
    "Set_Product_Promotion": {
        (0, "set"): ("{product} now has EGP {amount} off.", "Customers pay EGP {final}."),
        (0, "remove"): ("The discount on {product} was removed.", ""),
        -1: ("The discount must be between 0 and 50% of the price.", "For {product} that is at most EGP {max}. Enter a smaller amount."),
    },
    # ---------------------------------------------------------------- rider
    "Set_Rider_Availability": {
        (0, "on"): ("You're on shift.", "New deliveries in your zone can be assigned to you."),
        (0, "off"): ("You're off shift.", "You won't get new deliveries until you switch back on."),
        -3: ("We couldn't find your rider account.", "Sign out and sign in again."),
    },
    "Mark_Picked_Up": {
        0: ("Picked up from {business}.", "Head to {address}."),
        -1: ("We couldn't find this delivery.", "Refresh your list."),
        -4: ("This delivery was already picked up or cancelled.", "Refresh your list to see its status."),
    },
    "Mark_Delivered": {
        0: ("Delivered. Nice work.", "The customer can now rate the delivery."),
        -1: ("We couldn't find this delivery.", "Refresh your list."),
        -4: ("Pick the order up before marking it delivered.", "Tap 'Picked up' first."),
    },
    # ---------------------------------------------------------------- customer
    "Add_Customer_Address": {
        0: ("{address} was added and is now your active address.", "Businesses and carts now follow this address."),
        -1: ("An address needs a description and a zone.", "Describe the place and pick its zone."),
        -3: ("We couldn't find your customer account.", "Sign out and sign in again."),
    },
    "Update_Address": {
        0: ("The address was updated.", ""),
        -1: ("An address needs a description and a zone.", "Describe the place and pick its zone."),
        -3: ("This address isn't yours.", "You can only change your own addresses."),
        -4: ("This address has an order on the way.", "Wait until the order is delivered or cancelled, then edit it."),
    },
    "Delete_Address": {
        0: ("The address was deleted.", ""),
        -1: ("We couldn't find that address.", "Refresh the page."),
        -3: ("This address isn't yours.", "You can only delete your own addresses."),
        -4: ("This address is used by a cart or a past order, so it can't be deleted.",
             "You can edit it instead, or simply make another address active."),
    },
    "Change_Active_Address": {
        0: ("{address} is now your active address.", "You'll see businesses and your cart for this address."),
        -3: ("This address isn't yours.", "Pick one of your own addresses."),
    },
    "Add_Card": {
        0: ("Card ending in {last4} was saved.", ""),
        -1: ("The card details are not valid.", "Enter all 16 digits, the name on the card and an expiry date that hasn't passed."),
        -2: ("This card is already saved.", "Pick it at checkout."),
        -3: ("We couldn't find your customer account.", "Sign out and sign in again."),
    },
    "Create_Cart": {
        0: ("A new cart was started for {address}.", "Browse businesses in your zone and add products."),
        -1: ("You don't have an active address yet.", "Add an address first, then start a cart."),
        -2: ("You already have a cart for this address.", "Keep adding to it from any business page."),
        -3: ("Your account is blacklisted, so you can't order.", "Contact support."),
    },
    "Add_To_Cart": {
        0: ("{qty} × {product} added to your cart.", ""),
        -1: ("Choose a quantity of at least 1.", "Enter how many you want."),
        -4: ("This product can't be added right now.",
             "It may be unavailable, the business may be closed, or your active address changed. Refresh and try again."),
        -5: ("This business doesn't deliver to your active address.", "Change your active address or choose a business in your zone."),
        -6: ("You can order at most 10 of one product.", "Lower the quantity (you may already have some in your cart)."),
    },
    "Remove_From_Cart": {
        0: ("{product} was removed from your cart.", ""),
        -1: ("That product is not in your cart.", "Refresh your cart."),
        -4: ("This cart can no longer be changed.", "It was checked out or belongs to another address."),
    },
    "Checkout_Cart": {
        0: ("Order placed. EGP {total} — riders are being assigned.", "Follow it live under My orders."),
        -1: ("Choose how you want to pay.", "Pick Cash, Card or Wallet. If you used a voucher, it may have expired."),
        -3: ("You can't check out with this account or voucher.", "Your account may be blacklisted, or the voucher belongs to someone else. Contact support."),
        -4: ("Something in your cart changed.",
             "A product became unavailable, a business closed, the voucher was used, or your active address changed. Review the cart and try again."),
        -5: ("Some products don't deliver to your active address.", "Remove them or switch to an address in their zone."),
        (-7, "Wallet"): ("Your wallet balance is not enough for EGP {total}.", "Choose Cash or Card."),
        (-7, "Card"): ("Pick a saved card that hasn't expired.", "Add a new card under Addresses & cards, or choose Cash."),
        -7: ("The payment can't be made.", "Choose another payment method."),
        -8: ("No rider is available in your zone right now.", "Try again in a few minutes."),
        -9: ("Your cart is empty.", "Add products before checking out."),
    },
    "Cancel_Order": {
        0: ("Order #{order} was cancelled.", "{refund_note}"),
        -1: ("We couldn't find that order.", "Refresh your orders."),
        -4: ("This order can't be cancelled because part of it was already picked up or it's already cancelled.", "Contact the rider or support if there's a problem."),
    },
    "Reorder": {
        0: ("Order #{order} is back in a new cart.", "Review it and check out when ready."),
        -1: ("We couldn't find that order.", "Refresh your orders."),
        -2: ("That address already has an open cart.", "Check out or empty that cart first, or choose another address."),
        -3: ("You can't reorder to this address.", "Pick one of your own addresses. Blacklisted accounts can't order."),
        -5: ("That address is in a different zone from the original order.", "Pick an address in {zone}."),
        -9: ("None of these products can be ordered any more.", "Browse the businesses in your zone for alternatives."),
    },
    "Submit_Feedback": {
        0: ("Thanks — your review of {business} was posted.", ""),
        -1: ("A review needs a headline and a rating from 1 to 5.", "Add a short headline and pick the stars."),
        -2: ("You already reviewed this part of the order.", "Each part can be reviewed once. Your earlier review stays posted."),
        -4: ("You can review only after delivery.", "Come back once it arrives."),
    },
    "Rate_Rider": {
        0: ("Thanks — you rated {rider} {stars} out of 5.", ""),
        -1: ("The rider's rating is missing or not valid.", "Pick from 1 to 5 stars, then send it again."),
        -2: ("You already rated this delivery.", "Each delivery can be rated once. Your earlier rating stays."),
        -4: ("You can rate the rider only after delivery.", "Come back once it arrives."),
    },
    "Toggle_Favorite": {
        (0, "add"): ("{name} was added to your favourites.", ""),
        (0, "remove"): ("{name} was removed from your favourites.", ""),
        -1: ("We couldn't find that item.", "Refresh the page."),
        -3: ("We couldn't find your customer account.", "Sign out and sign in again."),
    },
}


def say(action, rc, variant=None, /, **ctx):
    """Return a flash dict {kind, title, fix} for a procedure's return code rc."""
    table = M.get(action, {})
    msg = table.get((rc, variant)) or table.get(rc)
    if msg is None:
        if rc == 0:
            msg = ("Done.", "")
        else:
            msg = GENERIC.get(rc, ("We couldn't complete this action.", "Review your input and try again."))
    safe = defaultdict(str, {k: ("" if v is None else v) for k, v in ctx.items()})
    title, fix = (part.format_map(safe) for part in msg)
    return {"kind": "ok" if rc == 0 else "bad", "title": title, "fix": fix}
