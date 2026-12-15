"""Template filters: how money, dates, zones and percentages are shown."""
from datetime import datetime, time
from decimal import Decimal

ZONE_COLORS = {"Maadi": "maadi", "Zamalek": "zamalek", "New Cairo": "newcairo", "Heliopolis": "helio"}
EXTRA_COLORS = ["teal", "rust", "slate", "olive"]


def money(v):
    if v is None:
        return "—"
    return f"{Decimal(v):,.2f}"


def hm(v):
    if v is None:
        return "—"
    if isinstance(v, (datetime, time)):
        return v.strftime("%H:%M")
    return str(v)[:5]


def day(v):
    if v is None:
        return "—"
    return v.strftime("%a %d %b %Y").replace(" 0", " ")


def stamp(v):
    if v is None:
        return "—"
    return v.strftime("%d %b, %H:%M").lstrip("0")


def zone_color(name):
    if not name:
        return "slate"
    return ZONE_COLORS.get(name) or EXTRA_COLORS[sum(map(ord, name)) % len(EXTRA_COLORS)]


def pct(v, top):
    try:
        return 0 if not top else max(2, round(float(v or 0) / float(top) * 100))
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


FILTERS = {"money": money, "hm": hm, "day": day, "stamp": stamp, "zc": zone_color, "pct": pct}
