"""Example app for envgaps: reads DATABASE_URL, PORT and SMTP_URL."""

import os

DATABASE_URL = os.environ["DATABASE_URL"]
PORT = int(os.getenv("PORT", "3000"))
SMTP_URL = os.environ.get("SMTP_URL")
