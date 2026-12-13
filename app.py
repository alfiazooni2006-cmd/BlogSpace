import os
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

ROOT = os.path.abspath(os.path.dirname(__file__))
os.makedirs(os.path.join(ROOT, "instance"), exist_ok=True)
app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "replace-this-secret-key")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(ROOT, "instance", "blog.db")
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
db = SQLAlchemy(app)

CATEGORIES = ["Technology", "Education", "Lifestyle", "Travel", "Creativity", "Other"]

likes = db.Table("likes",
    db.Column("user_id", db.Integer, db.ForeignKey("user.id"), primary_key=True),
    db.Column("post_id", db.Integer, db.ForeignKey("post.id"), primary_key=True)
)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(40), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    bio = db.Column(db.String(240), default="Sharing thoughts, one story at a time.")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    posts = db.relationship("Post", backref="author", lazy=True, cascade="all, delete-orphan")
    liked_posts = db.relationship("Post", secondary=likes, back_populates="liked_by")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    body = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), default="Other")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    comments = db.relationship("Comment", backref="post", lazy=True, cascade="all, delete-orphan")
    liked_by = db.relationship("User", secondary=likes, back_populates="liked_posts")

class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    body = db.Column(db.String(1000), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    commenter = db.relationship("User", backref="comments")

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def common():
    user = db.session.get(User, session.get("user_id")) if session.get("user_id") else None
    return {"current_user": user, "categories": CATEGORIES}

@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    query = Post.query
    if search:
        query = query.filter(db.or_(Post.title.ilike(f"%{search}%"), Post.body.ilike(f"%{search}%")))
    if category in CATEGORIES:
        query = query.filter_by(category=category)
    posts = query.order_by(Post.created_at.desc()).all()
    return render_template("index.html", posts=posts, search=search, selected_category=category)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not username or not email or len(password) < 6:
            flash("Complete all fields. Password must be at least 6 characters.", "danger")
        elif User.query.filter(db.or_(User.username == username, User.email == email)).first():
            flash("That username or email is already registered.", "danger")
        else:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user); db.session.commit()
            flash("Your account is ready. Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        user = User.query.filter(db.or_(User.email == identity.lower(), User.username == identity)).first()
        if user and user.check_password(request.form.get("password", "")):
            session.clear(); session["user_id"] = user.id
            flash("Welcome back, " + user.username + "!", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect login details. Try again.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear(); flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    user = db.session.get(User, session["user_id"])
    posts = Post.query.filter_by(user_id=user.id).order_by(Post.created_at.desc()).all()
    return render_template("dashboard.html", user=user, posts=posts,
        comment_count=Comment.query.filter_by(user_id=user.id).count(),
        likes_received=sum(len(p.liked_by) for p in posts))

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    user = db.session.get(User, session["user_id"])
    if request.method == "POST":
        bio = request.form.get("bio", "").strip()
        user.bio = bio[:240]
        db.session.commit()
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))
    return render_template("profile.html", user=user)

@app.route("/post/new", methods=["GET", "POST"])
@login_required
def new_post():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        category = request.form.get("category", "Other")
        if not title or not body:
            flash("Please enter both a title and story.", "danger")
        else:
            post = Post(title=title, body=body, category=category if category in CATEGORIES else "Other", user_id=session["user_id"])
            db.session.add(post); db.session.commit()
            flash("Your story is now live!", "success")
            return redirect(url_for("post_detail", post_id=post.id))
    return render_template("post_form.html", post=None)

@app.route("/post/<int:post_id>")
def post_detail(post_id):
    post = Post.query.get_or_404(post_id)
    comments = Comment.query.filter_by(post_id=post.id).order_by(Comment.created_at.asc()).all()
    liked = bool(session.get("user_id") and any(u.id == session["user_id"] for u in post.liked_by))
    return render_template("post_detail.html", post=post, comments=comments, liked=liked)

@app.route("/post/<int:post_id>/edit", methods=["GET", "POST"])
@login_required
def edit_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.user_id != session["user_id"]:
        flash("You can edit only your own stories.", "danger")
        return redirect(url_for("post_detail", post_id=post.id))
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        category = request.form.get("category", "Other")
        if title and body:
            post.title, post.body = title, body
            post.category = category if category in CATEGORIES else "Other"
            db.session.commit(); flash("Story updated.", "success")
            return redirect(url_for("post_detail", post_id=post.id))
        flash("Title and story cannot be empty.", "danger")
    return render_template("post_form.html", post=post)

@app.route("/post/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id):
    post = Post.query.get_or_404(post_id)
    if post.user_id != session["user_id"]:
        flash("You can delete only your own stories.", "danger")
    else:
        db.session.delete(post); db.session.commit(); flash("Story deleted.", "info")
    return redirect(url_for("index"))

@app.route("/post/<int:post_id>/like", methods=["POST"])
@login_required
def like_post(post_id):
    post = Post.query.get_or_404(post_id)
    user = db.session.get(User, session["user_id"])
    if user in post.liked_by:
        post.liked_by.remove(user)
    else:
        post.liked_by.append(user)
    db.session.commit()
    return redirect(request.referrer or url_for("post_detail", post_id=post.id))

@app.route("/post/<int:post_id>/comment", methods=["POST"])
@login_required
def add_comment(post_id):
    post = Post.query.get_or_404(post_id)
    body = request.form.get("body", "").strip()
    if body:
        db.session.add(Comment(body=body, user_id=session["user_id"], post_id=post.id))
        db.session.commit(); flash("Comment posted.", "success")
    else:
        flash("Comment cannot be empty.", "danger")
    return redirect(url_for("post_detail", post_id=post.id))

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        flash("Thanks for your message! This demo contact form does not send email.", "success")
        return redirect(url_for("contact"))
    return render_template("contact.html")

@app.errorhandler(404)
def missing(error):
    return render_template("404.html"), 404

with app.app_context():
    db.create_all()

if __name__ == "__main__":
    app.run(debug=True)
