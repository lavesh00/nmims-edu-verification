"""Email service - sends real emails via SMTP when configured, otherwise logs to console."""
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.config import (
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD,
    SMTP_FROM_NAME, SMTP_FROM_EMAIL, SMTP_ENABLED,
)

logger = logging.getLogger(__name__)


def _send_email(to_email: str, subject: str, html_body: str):
    """Send an email. Uses SMTP when SMTP_ENABLED=true, otherwise logs to console."""
    if not to_email:
        logger.warning("No recipient email provided, skipping email send")
        return

    if SMTP_ENABLED and SMTP_USER and SMTP_PASSWORD:
        try:
            msg = MIMEMultipart("alternative")
            msg["From"] = f"{SMTP_FROM_NAME} <{SMTP_FROM_EMAIL}>"
            msg["To"] = to_email
            msg["Subject"] = subject
            msg.attach(MIMEText(html_body, "html"))

            with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
                server.starttls()
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.sendmail(SMTP_FROM_EMAIL, to_email, msg.as_string())

            logger.info(f"[EMAIL] Sent to {to_email}: {subject}")
        except Exception as e:
            logger.error(f"[EMAIL] Failed to send to {to_email}: {e}")
            # Fall through to console log as backup
            _log_email(to_email, subject, html_body)
    else:
        _log_email(to_email, subject, html_body)


def _log_email(to_email: str, subject: str, body: str):
    """Log email to console (fallback when SMTP is not configured)."""
    print(f"\n{'='*60}")
    print(f"EMAIL (console mode - set SMTP_ENABLED=true to send real emails)")
    print(f"{'='*60}")
    print(f"To: {to_email}")
    print(f"Subject: {subject}")
    print(f"Body: (HTML content, {len(body)} chars)")
    print(f"{'='*60}\n")


def send_rejection_email(to_email: str, student_name: str, reason: str, resubmit_link: str = ""):
    """Send rejection notification email."""
    subject = "NMIMS Verification - Application Rejected"
    resubmit_html = f'<p>You may resubmit your application at: <a href="{resubmit_link}">{resubmit_link}</a></p>' if resubmit_link else ""
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px;">
    <h2 style="color: #8B0000;">SVKM's NMIMS - Education Verification</h2>
    <p>Dear {student_name},</p>
    <p>We regret to inform you that your education verification application has been <strong style="color: red;">rejected</strong>.</p>
    <div style="background: #fff3f3; border-left: 4px solid #f44336; padding: 12px; margin: 16px 0;">
        <strong>Reason:</strong> {reason}
    </div>
    {resubmit_html}
    <p>If you have questions, please contact the Examination Department.</p>
    <p>Regards,<br>NMIMS Verification Team</p>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_approval_email(to_email: str, student_name: str, application_id: str):
    """Send approval notification email with verified document info."""
    subject = "NMIMS Verification - Application Approved"
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px;">
    <h2 style="color: #8B0000;">SVKM's NMIMS - Education Verification</h2>
    <p>Dear {student_name},</p>
    <p>Your education verification application (<strong>{application_id[:8].upper()}</strong>) has been <strong style="color: green;">approved</strong>.</p>
    <div style="background: #e8f5e9; border-left: 4px solid #4caf50; padding: 12px; margin: 16px 0;">
        <strong>Status: VERIFIED</strong><br>
        Your educational credentials have been verified and confirmed as authentic by NMIMS University.
    </div>
    <p>The verification confirmation document is available for download from the portal.</p>
    <p>Regards,<br>NMIMS Verification Team</p>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_verification_email(to_email: str, name: str, token: str = ""):
    """Send email verification link."""
    subject = "NMIMS Verification - Verify Your Email"
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px;">
    <h2 style="color: #8B0000;">SVKM's NMIMS - Education Verification</h2>
    <p>Dear {name},</p>
    <p>Please verify your email address to complete your registration.</p>
    <p>Verification Token: <strong>{token}</strong></p>
    <p>Regards,<br>NMIMS Verification Team</p>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_forward_email(to_emails: list, student_name: str, application_id: str, sender_name: str):
    """Send forwarding notification to reviewers."""
    subject = f"NMIMS Verification - Application Forwarded for Review ({application_id[:8].upper()})"
    for email in to_emails:
        html = f"""
        <html><body style="font-family: Arial, sans-serif; margin: 20px;">
        <h2 style="color: #8B0000;">SVKM's NMIMS - Education Verification</h2>
        <p>Dear Reviewer,</p>
        <p>A verification application has been forwarded to you for review.</p>
        <div style="background: #e3f2fd; border-left: 4px solid #2196f3; padding: 12px; margin: 16px 0;">
            <strong>Application Reference:</strong> {application_id[:8].upper()}<br>
            <strong>Student:</strong> {student_name}<br>
            <strong>Forwarded by:</strong> {sender_name}
        </div>
        <p>Please log in to the admin portal to review this application.</p>
        <p>Regards,<br>NMIMS Verification Team</p>
        </body></html>
        """
        _send_email(email, subject, html)


def send_payment_reminder(to_email: str, student_name: str, amount: float, link: str = ""):
    """Send payment reminder."""
    subject = "NMIMS Verification - Payment Reminder"
    link_html = f'<p>Payment Link: <a href="{link}">{link}</a></p>' if link else ""
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px;">
    <h2 style="color: #8B0000;">SVKM's NMIMS - Education Verification</h2>
    <p>Dear {student_name},</p>
    <p>This is a reminder to complete your payment of <strong>Rs. {amount}/-</strong> for your education verification application.</p>
    {link_html}
    <p>Regards,<br>NMIMS Verification Team</p>
    </body></html>
    """
    _send_email(to_email, subject, html)
