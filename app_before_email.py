import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from flask import Flask, render_template, request, flash, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from email_validator import validate_email, EmailNotValidError

load_dotenv()

app = Flask(__name__, instance_relative_config=True)

app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "development-key-change-before-deployment")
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


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/contact", methods=["POST"])
def contact():
    # Simple spam protection
    if request.form.get("website"):
        flash("Your message could not be submitted.", "error")
        return redirect(url_for("home") + "#contact")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    subject = request.form.get("subject", "").strip()
    message = request.form.get("message", "").strip()

    if not all([name, email, subject, message]):
        flash("Please complete all the contact form fields.", "error")
        return redirect(url_for("home") + "#contact")

    if len(name) > 100 or len(email) > 150 or len(subject) > 150 or len(message) > 5000:
        flash("One or more fields are too long.", "error")
        return redirect(url_for("home") + "#contact")

    try:
        email = validate_email(email, check_deliverability=False).normalized
    except EmailNotValidError:
        flash("Please enter a valid email address.", "error")
        return redirect(url_for("home") + "#contact")

    new_message = ContactMessage(
        name=name,
        email=email,
        subject=subject,
        message=message
    )

    db.session.add(new_message)
    db.session.commit()

    flash("Thank you! Your message has been received.", "success")
    return redirect(url_for("home") + "#contact")


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
