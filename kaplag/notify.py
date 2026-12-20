from flask import current_app
from flask_mail import Mail, Message

mail = Mail()


def send(to, subject, body):
    config = current_app.config
    if not (to and config.get("MAIL_SERVER") and config.get("MAIL_DEFAULT_SENDER")):
        return False
    try:
        mail.send(Message(subject, recipients=[to], body=body))
        return True
    except Exception:
        current_app.logger.warning("Mail delivery failed. Check SMTP settings.")
        return False
