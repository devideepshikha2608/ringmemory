"""Normalize identifiers so the same phone, email or address always compares equal.

Strength levels follow knowledge/03_identifier_guide.md.
"""

import re

STRENGTH = {
    "device": "strong",
    "phone": "strong",
    "email": "strong",
    "address": "medium",
    "employer": "medium",
}


def norm_phone(value):
    return re.sub(r"\D", "", value)[-10:]


def norm_email(value):
    user, _, domain = value.strip().lower().partition("@")
    if domain in {"gmail.com", "outlook.com", "yahoo.com"}:
        user = user.split("+")[0]
    if domain == "gmail.com":
        user = user.replace(".", "")
    return f"{user}@{domain}"


def norm_address(value):
    """Street line only: drops apartment number and city, so units in one building match."""
    street = value.split(",")[0].lower()
    street = re.sub(r"\b(street)\b", "st", street)
    street = re.sub(r"\b(avenue)\b", "ave", street)
    return re.sub(r"\s+", " ", street).strip()


def norm_employer(value):
    return re.sub(r"[^a-z0-9 ]", "", value.lower()).strip()


def extract(app):
    """Return [(type, normalized value), ...] for one application."""
    return [
        ("device", app["device_id"].strip().lower()),
        ("phone", norm_phone(app["phone"])),
        ("email", norm_email(app["email"])),
        ("address", norm_address(app["address"])),
        ("employer", norm_employer(app["employer"])),
    ]
