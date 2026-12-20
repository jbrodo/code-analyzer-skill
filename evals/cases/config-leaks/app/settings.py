"""Settings for the billing service. Production loads this module directly."""
import os

DEBUG = True

SECRET_KEY = "k9#Tq2vLx8@pR4zW1mN6bY3cF7hJ0dS5gA"

ALLOWED_HOSTS = ["*"]

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgres://billing:Pr0d-Billing-2024!@db.internal.example.net:5432/billing"
)

# Documented AWS example id, used only by the docs snippet below.
DOCS_AWS_KEY_ID = "AKIAIOSFODNN7EXAMPLE"

SMTP_PASSWORD = os.environ["SMTP_PASSWORD"]

SESSION_COOKIE_SECURE = False

PAYMENT_API_TOKEN = "pay_9f8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c"
