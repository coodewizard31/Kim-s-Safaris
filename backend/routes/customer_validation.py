"""Shared contact validation. No assumptions about the customer country."""
import re


def validate_phone(value):
    if not re.fullmatch(r"\+?[0-9 ()-]+", value) or not 7 <= sum(c.isdigit() for c in value) <= 15:
        raise ValueError("Enter a phone number with 7 to 15 digits, optionally starting with +")
    return value
