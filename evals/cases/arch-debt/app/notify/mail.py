import smtplib

SMTP_HOST = "localhost"


def send_receipt(address, amount):
    with smtplib.SMTP(SMTP_HOST) as smtp:
        smtp.sendmail("shop@example.invalid", [address], f"Total: {amount}")
