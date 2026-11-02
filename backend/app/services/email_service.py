"""Email service - sends real emails via SMTP when configured, otherwise logs to console."""
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from html import escape as _html_escape
from app.config import (
    SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD,
    SMTP_FROM_NAME, SMTP_FROM_EMAIL, SMTP_ENABLED,
    FRONTEND_URL,
)
from urllib.parse import urlencode


def _e(value: str) -> str:
    """HTML-escape a user-supplied string before embedding in email HTML."""
    return _html_escape(str(value or ""), quote=True)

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

            with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=15) as server:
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


def send_rejection_email(to_email: str, student_name: str, reason: str, resubmit_link: str = "", tracking_number: str = ""):
    """Send rejection notification email with resubmit link."""
    subject = "NMIMS Verification - Application Rejected"

    # Build a resubmit link that pre-fills tracking info (no new payment needed)
    resubmit_html = ""
    if tracking_number and to_email:
        query = urlencode({"tracking": tracking_number, "email": to_email})
        resubmit_url = f"{FRONTEND_URL}/resubmit?{query}"
        resubmit_html = f"""
        <p>You can update your application and resubmit <strong>without paying again</strong>:</p>
        <div style="text-align: center; margin: 20px 0;">
            <a href="{resubmit_url}"
               style="background: #CF0015; color: #fff; padding: 12px 32px; text-decoration: none;
                      border-radius: 6px; font-weight: bold; display: inline-block;">
                Update &amp; Resubmit Application
            </a>
        </div>
        """
    elif resubmit_link:
        resubmit_html = f'<p>You may resubmit your application at: <a href="{resubmit_link}">{resubmit_link}</a></p>'

    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px;">
    <h2 style="color: #CF0015;">SVKM's NMIMS - Education Verification</h2>
    <p>Dear {_e(student_name)},</p>
    <p>We regret to inform you that your education verification application has been <strong style="color: red;">rejected</strong>.</p>
    <div style="background: #fff3f3; border-left: 4px solid #f44336; padding: 12px; margin: 16px 0;">
        <strong>Reason:</strong> {_e(reason)}
    </div>
    {resubmit_html}
    <p>If you have questions, please contact the Examination Department.</p>
    <p style="font-size: 13px; color: #888; margin-top: 24px; border-top: 1px solid #eee; padding-top: 12px;">
        Regards,<br><strong>NMIMS Verification Team</strong>
    </p>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_approval_email(to_email: str, student_name: str, application_id: str, tracking_number: str = ""):
    """Send approval notification email with verified document info, invoice, and tracking link."""
    subject = "NMIMS Verification - Application Approved"

    track_link_html = ""
    if tracking_number and to_email:
        query = urlencode({"tracking": tracking_number, "email": to_email})
        track_url = f"{FRONTEND_URL}/track-status?{query}"
        track_link_html = f"""
        <div style="text-align: center; margin: 20px 0;">
            <a href="{track_url}"
               style="background: #4caf50; color: #fff; padding: 12px 32px; text-decoration: none;
                      border-radius: 6px; font-weight: bold; display: inline-block;">
                View &amp; Download Verification Documents
            </a>
        </div>
        """

    # Invoice / bill download reminder
    invoice_html = f"""
    <div style="background: #fff8e1; border-left: 4px solid #ff9800; padding: 12px; margin: 16px 0;">
        <strong>📄 Tax Invoice / Bill</strong>
        <p style="margin: 8px 0 0 0; font-size: 14px; color: #555;">
            Your tax invoice for this verification is available for download from your
            <a href="{FRONTEND_URL}/dashboard" style="color: #CF0015; font-weight: bold;">Dashboard</a>
            or from the Track Status page above.
        </p>
    </div>
    """

    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px;">
    <h2 style="color: #CF0015;">SVKM's NMIMS - Education Verification</h2>
    <p>Dear {_e(student_name)},</p>
    <p>Your education verification application (<strong>{_e(application_id[:8].upper())}</strong>) has been <strong style="color: green;">approved</strong>.</p>
    <div style="background: #e8f5e9; border-left: 4px solid #4caf50; padding: 12px; margin: 16px 0;">
        <strong>Status: VERIFIED</strong><br>
        Your educational credentials have been verified and confirmed as authentic by NMIMS University.
    </div>
    <p>The verification confirmation document is available for download from the portal:</p>
    {track_link_html}
    {invoice_html}
    <p style="font-size: 13px; color: #888; margin-top: 24px; border-top: 1px solid #eee; padding-top: 12px;">
        Regards,<br><strong>NMIMS Verification Team</strong>
    </p>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_verification_email(to_email: str, name: str, token: str = ""):
    """Send email verification link."""
    subject = "NMIMS Verification - Verify Your Email"
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px;">
    <h2 style="color: #8B0000;">SVKM's NMIMS - Education Verification</h2>
    <p>Dear {_e(name)},</p>
    <p>Please verify your email address to complete your registration.</p>
    <p>Verification Token: <strong>{_e(token)}</strong></p>
    <p>Regards,<br>NMIMS Verification Team</p>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_forward_email(to_emails: list, student_name: str, tracking_number: str, sender_name: str, token_map: dict = None, remark: str = ""):
    """Send forwarding notification to reviewers with tracking link."""
    subject = f"NMIMS Verification - Application Forwarded for Review ({tracking_number})"
    from urllib.parse import urlencode
    remark_html = (
        f'<div style="background: #fff3cd; border-left: 4px solid #ffc107; padding: 12px; margin: 16px 0;">'
        f'<strong>Reason for forwarding:</strong><br>{_e(remark)}</div>'
    ) if remark else ""
    for email in to_emails:
        params = {"tracking": tracking_number, "email": email}
        if token_map and email in token_map:
            params["forward_token"] = token_map[email]
        query = urlencode(params)
        track_url = f"{FRONTEND_URL}/track-status?{query}"
        html = f"""
        <html><body style="font-family: Arial, sans-serif; margin: 20px;">
        <h2 style="color: #8B0000;">SVKM's NMIMS - Education Verification</h2>
        <p>Dear Reviewer,</p>
        <p>A verification application has been forwarded to you for review.</p>
        <div style="background: #e3f2fd; border-left: 4px solid #2196f3; padding: 12px; margin: 16px 0;">
            <strong>Tracking Number:</strong> {_e(tracking_number)}<br>
            <strong>Student:</strong> {_e(student_name)}<br>
            <strong>Forwarded by:</strong> {_e(sender_name)}
        </div>
        {remark_html}
        <p>You can view the full application details using the link below:</p>
        <p><a href="{track_url}" style="background: #8B0000; color: white; padding: 10px 24px; text-decoration: none; border-radius: 4px; display: inline-block; font-weight: bold;">View Application Details</a></p>
        <p style="margin-top: 12px; font-size: 13px; color: #666;">Or copy this link: <a href="{track_url}">{track_url}</a></p>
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
    <p>Dear {_e(student_name)},</p>
    <p>This is a reminder to complete your payment of <strong>Rs. {_e(str(amount))}/-</strong> for your education verification application.</p>
    {link_html}
    <p>Regards,<br>NMIMS Verification Team</p>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_tracking_email(to_email: str, student_name: str, tracking_number: str, amount_paid: float, request_id: str = ""):
    """Send tracking number, invoice link, and application link after successful payment."""
    # Build a direct link to the track-status page with query params
    query = urlencode({"tracking": tracking_number, "email": to_email})
    track_url = f"{FRONTEND_URL}/track-status?{query}"

    # Invoice download link (backend generates PDF on the fly)
    invoice_html = ""
    if request_id:
        invoice_url = f"{FRONTEND_URL}/dashboard"
        invoice_html = f"""
        <div style="background: #fff8e1; border-left: 4px solid #ff9800; padding: 12px; margin: 16px 0;">
            <strong>📄 Tax Invoice</strong>
            <p style="margin: 8px 0 0 0; font-size: 14px; color: #555;">
                Your tax invoice for this payment is available for download from your
                <a href="{invoice_url}" style="color: #CF0015; font-weight: bold;">Dashboard</a>.
                You can also download it from the Track Status page.
            </p>
        </div>
        """

    subject = f"NMIMS Verification - Payment Confirmed | Tracking #{tracking_number}"
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px; color: #333;">
    <div style="max-width: 600px; margin: 0 auto;">
        <h2 style="color: #CF0015; border-bottom: 2px solid #CF0015; padding-bottom: 10px;">
            SVKM's NMIMS - Education Verification Portal
        </h2>

        <p>Dear {_e(student_name)},</p>

        <p>Your payment of <strong>Rs. {_e(f"{amount_paid:.2f}")}/-</strong> has been received successfully.
        Your verification application is now being processed.</p>

        <div style="background: #f0f7ff; border: 2px solid #CF0015; border-radius: 8px; padding: 20px; margin: 20px 0; text-align: center;">
            <p style="margin: 0 0 5px 0; font-size: 13px; color: #666;">Your Tracking Number</p>
            <p style="margin: 0; font-size: 28px; font-weight: bold; letter-spacing: 3px; color: #231f20;">{_e(tracking_number)}</p>
        </div>

        {invoice_html}

        <p>You can track your application status at any time using the link below:</p>

        <div style="text-align: center; margin: 24px 0;">
            <a href="{track_url}"
               style="background: #CF0015; color: #fff; padding: 12px 32px; text-decoration: none;
                      border-radius: 6px; font-weight: bold; display: inline-block;">
                Track My Application
            </a>
        </div>

        <div style="background: #f9f9f9; border-left: 4px solid #CF0015; padding: 12px; margin: 16px 0;">
            <strong>What happens next?</strong>
            <ol style="margin: 8px 0 0 0; padding-left: 20px; font-size: 14px; color: #555;">
                <li>Your payment will be verified by the Accounts Department.</li>
                <li>Once approved, your documents will be forwarded to the Examination Department.</li>
                <li>The Examination Department will verify your educational credentials.</li>
                <li>You will receive the verification report at this email once completed.</li>
            </ol>
        </div>

        <p style="font-size: 13px; color: #888; margin-top: 24px; border-top: 1px solid #eee; padding-top: 12px;">
            Please save this email for your records. If you have any questions, contact the Examination Department.<br>
            Regards,<br><strong>NMIMS Verification Team</strong>
        </p>
    </div>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_password_reset_email(to_email: str, user_name: str, token: str):
    """Send password reset link via email."""
    reset_url = f"{FRONTEND_URL}/reset-password?token={token}"
    subject = "NMIMS Verification Portal - Password Reset Request"
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px;">
    <h2 style="color: #8B0000;">SVKM's NMIMS - Password Reset</h2>
    <p>Dear {_e(user_name)},</p>
    <p>We received a request to reset your password for the NMIMS Education Verification Portal.</p>
    <p>Click the button below to set a new password:</p>
    <div style="text-align: center; margin: 24px 0;">
        <a href="{reset_url}"
           style="background: #8B0000; color: #fff; padding: 12px 32px; text-decoration: none;
                  border-radius: 6px; font-weight: bold; display: inline-block;">
            Reset My Password
        </a>
    </div>
    <p style="font-size: 13px; color: #666;">
        Or copy this link into your browser: <a href="{reset_url}">{reset_url}</a>
    </p>
    <p style="font-size: 13px; color: #888; margin-top: 16px;">
        This link will expire in <strong>1 hour</strong>. If you did not request this reset, you can safely ignore this email.
    </p>
    <p>Regards,<br><strong>NMIMS Verification Team</strong></p>
    </body></html>
    """
    _send_email(to_email, subject, html)


# ── Third-party agency account emails ──

def send_agency_registration_email(to_email: str, contact_name: str, legal_name: str):
    """Acknowledge a new agency registration that is awaiting admin approval."""
    subject = "NMIMS Verification - Agency Registration Received"
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px; color: #333;">
    <div style="max-width: 600px; margin: 0 auto;">
        <h2 style="color: #CF0015; border-bottom: 2px solid #CF0015; padding-bottom: 10px;">
            SVKM's NMIMS - Education Verification Portal
        </h2>
        <p>Dear {_e(contact_name)},</p>
        <p>Thank you for registering <strong>{_e(legal_name)}</strong> as a third-party verification agency.
        We have received your registration and it is now <strong>pending review</strong> by the NMIMS admin team.</p>
        <div style="background: #fff8e1; border-left: 4px solid #ff9800; padding: 12px; margin: 16px 0;">
            <strong>Status: PENDING APPROVAL</strong><br>
            You will not be able to log in until your registration has been approved.
        </div>
        <div style="background: #f9f9f9; border-left: 4px solid #CF0015; padding: 12px; margin: 16px 0;">
            <strong>What happens next?</strong>
            <ol style="margin: 8px 0 0 0; padding-left: 20px; font-size: 14px; color: #555;">
                <li>Our team will review your agency details and ID proof.</li>
                <li>You will receive an email at this address once a decision has been made.</li>
                <li>After approval, you can log in with this email address and the password you chose.</li>
            </ol>
        </div>
        <p style="font-size: 13px; color: #888; margin-top: 24px; border-top: 1px solid #eee; padding-top: 12px;">
            If you did not register on the NMIMS Verification Portal, please ignore this email.<br>
            Regards,<br><strong>NMIMS Verification Team</strong>
        </p>
    </div>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_agency_approval_email(to_email: str, contact_name: str, legal_name: str):
    """Tell an agency its registration was approved and it can now log in."""
    login_url = f"{FRONTEND_URL}/third-party/login"
    subject = "NMIMS Verification - Agency Registration Approved"
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px; color: #333;">
    <div style="max-width: 600px; margin: 0 auto;">
        <h2 style="color: #CF0015; border-bottom: 2px solid #CF0015; padding-bottom: 10px;">
            SVKM's NMIMS - Education Verification Portal
        </h2>
        <p>Dear {_e(contact_name)},</p>
        <p>We are pleased to inform you that the registration of <strong>{_e(legal_name)}</strong>
        has been <strong style="color: green;">approved</strong>.</p>
        <div style="background: #e8f5e9; border-left: 4px solid #4caf50; padding: 12px; margin: 16px 0;">
            <strong>Status: APPROVED</strong><br>
            Your agency account is now active. You can log in and submit verification requests.
        </div>
        <div style="text-align: center; margin: 24px 0;">
            <a href="{login_url}"
               style="background: #CF0015; color: #fff; padding: 12px 32px; text-decoration: none;
                      border-radius: 6px; font-weight: bold; display: inline-block;">
                Login to Portal
            </a>
        </div>
        <p style="font-size: 13px; color: #666;">
            Log in with this email address and the password you set during registration.
            If you have forgotten it, use the "Forgot Password?" option on the login page.<br>
            Or copy this link into your browser: <a href="{login_url}">{login_url}</a>
        </p>
        <p style="font-size: 13px; color: #888; margin-top: 24px; border-top: 1px solid #eee; padding-top: 12px;">
            Regards,<br><strong>NMIMS Verification Team</strong>
        </p>
    </div>
    </body></html>
    """
    _send_email(to_email, subject, html)


def send_agency_rejection_email(to_email: str, contact_name: str, legal_name: str, remarks: str):
    """Tell an agency its registration was rejected, with the admin's remarks."""
    subject = "NMIMS Verification - Agency Registration Rejected"
    html = f"""
    <html><body style="font-family: Arial, sans-serif; margin: 20px; color: #333;">
    <div style="max-width: 600px; margin: 0 auto;">
        <h2 style="color: #CF0015; border-bottom: 2px solid #CF0015; padding-bottom: 10px;">
            SVKM's NMIMS - Education Verification Portal
        </h2>
        <p>Dear {_e(contact_name)},</p>
        <p>We regret to inform you that the registration of <strong>{_e(legal_name)}</strong>
        as a third-party verification agency has been <strong style="color: red;">rejected</strong>.</p>
        <div style="background: #fff3f3; border-left: 4px solid #f44336; padding: 12px; margin: 16px 0;">
            <strong>Reason:</strong> {_e(remarks)}
        </div>
        <p>If you believe this was in error or would like more information, please contact the Examination Department.</p>
        <p style="font-size: 13px; color: #888; margin-top: 24px; border-top: 1px solid #eee; padding-top: 12px;">
            Regards,<br><strong>NMIMS Verification Team</strong>
        </p>
    </div>
    </body></html>
    """
    _send_email(to_email, subject, html)
