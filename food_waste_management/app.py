import os
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import func

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-secret-key")
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "mysql+pymysql://root:#Karunya20@localhost/food_waste_db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), default="user", nullable=False)
    food_items = db.relationship("FoodItem", backref="owner", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class FoodItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False, default="Other")
    quantity = db.Column(db.Float, nullable=False)
    unit = db.Column(db.String(20), nullable=False, default="kg")
    purchase_date = db.Column(db.Date, nullable=False, default=date.today)
    expiry_date = db.Column(db.Date, nullable=False)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)

    @property
    def status(self):
        days = (self.expiry_date - date.today()).days
        if days < 0:
            return "Expired"
        if days <= 3:
            return "Near Expiry"
        return "Fresh"

    @property
    def days_left(self):
        return (self.expiry_date - date.today()).days


class Donation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    food_item_id = db.Column(db.Integer, db.ForeignKey("food_item.id"), nullable=False)
    donor_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    recipient = db.Column(db.String(150), nullable=False)
    contact = db.Column(db.String(40), nullable=False)
    pickup_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(30), default="Requested", nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    food_item = db.relationship("FoodItem", backref="donations")
    donor = db.relationship("User", backref="donations")


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


def owner_or_admin(item):
    if item.user_id != current_user.id and current_user.role != "admin":
        abort(403)


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email, and a password of at least 8 characters.", "danger")
            return render_template("register.html")
        if User.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "warning")
            return render_template("register.html")
        user = User(name=name, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash("Your account has been created.", "success")
        return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    items = FoodItem.query.filter_by(user_id=current_user.id).order_by(FoodItem.expiry_date.asc()).all()
    total = len(items)
    near = sum(1 for x in items if x.status == "Near Expiry")
    expired = sum(1 for x in items if x.status == "Expired")
    fresh = total - near - expired
    donated = db.session.query(func.coalesce(func.sum(Donation.quantity), 0)).filter_by(donor_id=current_user.id).scalar()
    return render_template("dashboard.html", items=items, total=total, near=near,
                           expired=expired, fresh=fresh, donated=donated)


def validate_food_form():
    try:
        name = request.form["name"].strip()
        category = request.form.get("category", "Other")
        quantity = float(request.form["quantity"])
        unit = request.form.get("unit", "kg")
        purchase_date = date.fromisoformat(request.form["purchase_date"])
        expiry_date = date.fromisoformat(request.form["expiry_date"])
        notes = request.form.get("notes", "").strip()
        if not name or quantity <= 0:
            raise ValueError
        if expiry_date < purchase_date:
            flash("Expiry date cannot be earlier than purchase date.", "danger")
            return None
        return dict(name=name, category=category, quantity=quantity, unit=unit,
                    purchase_date=purchase_date, expiry_date=expiry_date, notes=notes)
    except (KeyError, ValueError):
        flash("Please enter valid product details and a quantity greater than zero.", "danger")
        return None


@app.route("/food/add", methods=["GET", "POST"])
@login_required
def add_food():
    if request.method == "POST":
        data = validate_food_form()
        if data:
            item = FoodItem(**data, user_id=current_user.id)
            db.session.add(item)
            db.session.commit()
            flash("Food item added successfully.", "success")
            return redirect(url_for("dashboard"))
    return render_template("food_form.html", item=None, today=date.today().isoformat())


@app.route("/food/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def edit_food(item_id):
    item = db.get_or_404(FoodItem, item_id)
    owner_or_admin(item)
    if request.method == "POST":
        data = validate_food_form()
        if data:
            for key, value in data.items():
                setattr(item, key, value)
            db.session.commit()
            flash("Food item updated.", "success")
            return redirect(url_for("dashboard"))
    return render_template("food_form.html", item=item, today=date.today().isoformat())


@app.route("/food/<int:item_id>/delete", methods=["POST"])
@login_required
def delete_food(item_id):
    item = db.get_or_404(FoodItem, item_id)
    owner_or_admin(item)
    if item.donations:
        flash("This item has donation records and cannot be deleted.", "warning")
    else:
        db.session.delete(item)
        db.session.commit()
        flash("Food item deleted.", "info")
    return redirect(url_for("dashboard"))


@app.route("/notifications")
@login_required
def notifications():
    items = FoodItem.query.filter_by(user_id=current_user.id).order_by(FoodItem.expiry_date.asc()).all()
    alerts = [x for x in items if x.status in ("Near Expiry", "Expired")]
    return render_template("notifications.html", alerts=alerts)


@app.route("/donations")
@login_required
def donations():
    records = Donation.query.filter_by(donor_id=current_user.id).order_by(Donation.created_at.desc()).all()
    items = FoodItem.query.filter_by(user_id=current_user.id).filter(FoodItem.expiry_date >= date.today()).all()
    return render_template("donations.html", records=records, items=items, today=date.today().isoformat())


@app.route("/donations/add", methods=["POST"])
@login_required
def add_donation():
    try:
        item = db.get_or_404(FoodItem, int(request.form["food_item_id"]))
        owner_or_admin(item)
        quantity = float(request.form["quantity"])
        recipient = request.form["recipient"].strip()
        contact = request.form["contact"].strip()
        pickup_date = date.fromisoformat(request.form["pickup_date"])
        if item.status == "Expired":
            flash("Expired food cannot be listed for donation.", "danger")
        elif quantity <= 0 or quantity > item.quantity or not recipient or not contact or pickup_date < date.today():
            flash("Check the donation details. Quantity must be available and pickup date cannot be in the past.", "danger")
        else:
            item.quantity -= quantity
            db.session.add(Donation(food_item_id=item.id, donor_id=current_user.id,
                                    quantity=quantity, recipient=recipient, contact=contact,
                                    pickup_date=pickup_date))
            db.session.commit()
            flash("Donation request recorded.", "success")
    except (KeyError, ValueError):
        flash("Please provide valid donation details.", "danger")
    return redirect(url_for("donations"))


@app.route("/reports")
@login_required
def reports():
    items = FoodItem.query.filter_by(user_id=current_user.id).all()
    donations = Donation.query.filter_by(donor_id=current_user.id).all()
    totals = {
        "items": len(items),
        "fresh": sum(x.status == "Fresh" for x in items),
        "near": sum(x.status == "Near Expiry" for x in items),
        "expired": sum(x.status == "Expired" for x in items),
        "donated": round(sum(x.quantity for x in donations), 2),
        "waste": round(sum(x.quantity for x in items if x.status == "Expired"), 2)
    }
    return render_template("reports.html", totals=totals)


@app.route("/admin")
@login_required
def admin():
    if current_user.role != "admin":
        abort(403)
    users = User.query.order_by(User.name).all()
    items = FoodItem.query.order_by(FoodItem.expiry_date).all()
    return render_template("admin.html", users=users, items=items)


@app.cli.command("create-admin")
def create_admin():
    """Create an admin: flask create-admin (set ADMIN_EMAIL and ADMIN_PASSWORD)."""
    email = os.getenv("ADMIN_EMAIL")
    password = os.getenv("ADMIN_PASSWORD")
    if not email or not password:
        print("Set ADMIN_EMAIL and ADMIN_PASSWORD environment variables.")
        return
    user = User.query.filter_by(email=email.lower()).first()
    if user:
        user.role = "admin"
        user.set_password(password)
    else:
        user = User(name="Administrator", email=email.lower(), role="admin")
        user.set_password(password)
        db.session.add(user)
    db.session.commit()
    print("Admin account created/updated.")


@app.cli.command("init-db")
def init_db():
    db.create_all()
    print("Database tables created.")


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
