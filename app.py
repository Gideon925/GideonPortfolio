import os
import logging
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage

from dotenv import load_dotenv
from flask import Flask, render_template, request, flash, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from email_validator import validate_email, EmailNotValidError

load_dotenv()

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__, instance_relative_config=True)

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY", "development-key-change-before-deployment"
)
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL",
    "sqlite:///" + os.path.join(app.instance_path, "portfolio.db")
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

os.makedirs(app.instance_path, exist_ok=True)

db = SQLAlchemy(app)
csrf = CSRFProtect(app)


class ContactMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), nullable=False)
    subject = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


def send_contact_email(name, sender_email, subject, message):
    """Send a visitor's message to the portfolio owner's inbox."""

    mail_username = os.getenv("MAIL_USERNAME")
    mail_password = os.getenv("MAIL_PASSWORD")
    recipient = os.getenv("CONTACT_RECIPIENT")

    if not all([mail_username, mail_password, recipient]):
        logger.error("Email settings are missing from the environment.")
        return False

    email_message = EmailMessage()
    email_message["Subject"] = f"Portfolio contact: {subject}"
    email_message["From"] = mail_username
    email_message["To"] = recipient
    email_message["Reply-To"] = sender_email

    email_message.set_content(
        f"""You have received a new message through your portfolio.

Name: {name}
Email: {sender_email}
Subject: {subject}

Message:
{message}
"""
    )

    try:
        with smtplib.SMTP(
            os.getenv("MAIL_SERVER", "smtp.gmail.com"),
            int(os.getenv("MAIL_PORT", "587")),
            timeout=20
        ) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(mail_username, mail_password)
            server.send_message(email_message)

        logger.info("Contact email sent successfully.")
        return True

    except (smtplib.SMTPException, OSError, ValueError):
        logger.exception("Could not send contact email.")
        return False


@app.route("/")
def home():
    return render_template("home.html", active_page="home")


@app.route("/about")
def about():
    return render_template("about.html", active_page="about")


@app.route("/skills")
def skills():
    return render_template("skills.html", active_page="skills")


@app.route("/projects")
def projects():
    return render_template("projects.html", active_page="projects")


@app.route("/journey")
def journey():
    return render_template("journey.html", active_page="journey")


@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "GET":
        return render_template("contact.html", active_page="contact")

    # Simple spam protection
    if request.form.get("website"):
        flash("Your message could not be submitted.", "error")
        return redirect(url_for("contact"))

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    subject = request.form.get("subject", "").strip()
    message = request.form.get("message", "").strip()

    if not all([name, email, subject, message]):
        flash("Please complete all the contact form fields.", "error")
        return redirect(url_for("contact"))

    if (
        len(name) > 100
        or len(email) > 150
        or len(subject) > 150
        or len(message) > 5000
    ):
        flash("One or more fields are too long.", "error")
        return redirect(url_for("contact"))

    try:
        email = validate_email(
            email, check_deliverability=False
        ).normalized
    except EmailNotValidError:
        flash("Please enter a valid email address.", "error")
        return redirect(url_for("contact"))

    new_message = ContactMessage(
        name=name,
        email=email,
        subject=subject,
        message=message
    )

    try:
        db.session.add(new_message)
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.exception("Could not save contact message.")
        flash("Your message could not be saved. Please try again.", "error")
        return redirect(url_for("contact"))

    email_sent = send_contact_email(name, email, subject, message)

    if email_sent:
        flash("Thank you! Your message has been sent successfully.", "success")
    else:
        flash(
            "Your message was saved, but the email notification could not "
            "be sent. Please try another contact method.",
            "error"
        )

    return redirect(url_for("contact"))


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
