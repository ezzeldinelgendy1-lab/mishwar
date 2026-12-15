"""Calculations made in Python: the arrival estimate and the zone ranking.

They only present data that the database returned, and need no database to test.
"""
from datetime import timedelta

from .filters import hm


def estimate_arrival(sub, zone_avg, now):
    """Predict when a part of an order arrives, from data the database already has:
    the business's promised delivery time and the zone's real average ride time."""
    promise = sub["expected_delivery_time"] or 30
    ride = float(zone_avg) if zone_avg is not None else promise / 2
    if sub["status"] == "Picked Up" and sub["picked_up_at"]:
        eta = sub["picked_up_at"] + timedelta(minutes=ride)
        basis = f"picked up at {hm(sub['picked_up_at'])} + this zone's real average ride of {ride:.0f} min"
    elif sub["status"] in ("Assigned", "Placed"):
        start = sub["assigned_at"] or now
        eta = max(start + timedelta(minutes=promise), now + timedelta(minutes=ride))
        basis = f"{sub['business_name']} usually delivers in {promise} min; rides in this zone take about {ride:.0f} min"
    else:
        return None
    mins = round((eta - now).total_seconds() / 60)
    return {"eta": eta, "mins": mins, "late": mins < 0, "basis": basis}


def rank_zones(table):
    """Score every zone row and return the (strongest, weakest) rows.

    Each zone is placed between 0 (worst) and 1 (best) on every measure and the four
    places are added up. A zone with no data on a measure gets 0 for it. The weakest is
    None when there is only one zone or when all zones tie.
    """
    for r in table:
        r["score"] = 0.0
    for key, higher_better in (("businesses", True), ("orders", True), ("commission", True), ("speed", False)):
        known = sorted({r[key] for r in table if r[key] is not None})
        for r in table:
            if r[key] is None:
                continue
            place = known.index(r[key]) / (len(known) - 1) if len(known) > 1 else 0.5
            r["score"] += place if higher_better else 1 - place
    best = max(table, key=lambda r: r["score"]) if table else None
    worst = min(table, key=lambda r: r["score"]) if len(table) > 1 else None
    if best and worst and best["score"] == worst["score"]:
        worst = None
    return best, worst
