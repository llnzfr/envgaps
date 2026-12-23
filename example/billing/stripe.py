"""Example billing module: reads STRIPE_SECRET_KEY."""

import os


def charge(amount: int) -> str:
    key = os.environ["STRIPE_SECRET_KEY"]
    return f"charged {amount} with key {key[:3]}..."
