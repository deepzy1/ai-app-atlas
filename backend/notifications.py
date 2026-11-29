"""Optional SMTP delivery. Database commits happen before this background task."""
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage

log = logging.getLogger(__name__)

def notify_lead(lead_id, client_email):
    host = os.getenv('SMTP_HOST')
    sender, recipient = os.getenv('SMTP_FROM'), os.getenv('DEVELOPER_EMAIL')
    if not all([host, sender, recipient]): return
    try:
        message = EmailMessage()
        message['Subject'] = f'New AI App Atlas enquiry #{lead_id}'
        message['From'], message['To'] = sender, recipient
        message.set_content(f'A new enquiry has been saved. Sign in to your private AI App Atlas dashboard at /admin/leads to review enquiry #{lead_id}.')
        implicit_tls = os.getenv('SMTP_SSL', 'false').lower() == 'true'
        port = int(os.getenv('SMTP_PORT', '465' if implicit_tls else '587'))
        client_type = smtplib.SMTP_SSL if implicit_tls else smtplib.SMTP
        kwargs = {'context': ssl.create_default_context()} if implicit_tls else {}
        with client_type(host, port, timeout=10, **kwargs) as smtp:
            if not implicit_tls:
                smtp.starttls(context=ssl.create_default_context())
            if os.getenv('SMTP_USERNAME'):
                smtp.login(os.environ['SMTP_USERNAME'], os.getenv('SMTP_PASSWORD', ''))
            smtp.send_message(message)
            if os.getenv('SMTP_CLIENT_CONFIRMATION', 'false').lower() == 'true':
                confirmation = EmailMessage()
                confirmation['Subject'] = 'Your AI App Atlas enquiry was received'
                confirmation['From'], confirmation['To'] = sender, client_email
                confirmation.set_content('Thank you. Your enquiry is saved for the developer to review and discuss with you. No quotation or delivery date is confirmed yet. Keep your private deletion code from the submission confirmation if you wish to remove your enquiry.')
                smtp.send_message(confirmation)
    except Exception:
        # No SMTP credentials, enquiry text or client contact details in logs.
        log.warning('Optional enquiry email delivery failed; enquiry remains saved.')
