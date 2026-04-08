"""Send weekly summary email via Gmail SMTP."""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def send_weekly_email(profile, subject, body_text):
    """Send an email with the weekly summary via Gmail SMTP.

    Reads credentials from environment variables first, falls back to profile dict.
    Requires a Gmail App Password (not a regular password).
    """
    sender = os.environ.get("SENDER_EMAIL") or profile.get("Sender_Email")
    receiver = os.environ.get("RECEIVER_EMAIL") or profile.get("Receiver_Email")
    password = os.environ.get("EMAIL_PASSWORD") or profile.get("Email_Password")

    if not sender or not receiver:
        print("[ERROR] Sender or receiver email not configured. Update your profile.")
        return False

    if not password:
        print("[ERROR] Gmail App Password not configured. Update your profile.")
        print("Create one at: https://myaccount.google.com/apppasswords")
        return False

    msg = MIMEMultipart()
    msg["From"] = sender
    msg["To"] = receiver
    msg["Subject"] = subject
    msg.attach(MIMEText(body_text, "plain"))

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(sender, password)
            server.send_message(msg)
        print(f"Email sent successfully to {receiver}!")
        return True
    except smtplib.SMTPAuthenticationError:
        print("[ERROR] Authentication failed. Check your Gmail App Password.")
        print("Make sure 2-Step Verification is enabled and you're using an App Password.")
        return False
    except Exception as e:
        print(f"[ERROR] Failed to send email: {e}")
        return False
