import os
from flask import Flask, render_template, request, redirect, url_for, flash, session, g, send_from_directory, abort
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from models import db, User, Job, Application
from werkzeug.utils import secure_filename
from dotenv import load_dotenv

# Load .env if present
load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'change_this_secret_for_prod')
# Expect DATABASE_URL in env (.env). Example: mysql+pymysql://root:pass@localhost:3306/job_portal_db
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', f"sqlite:///{os.path.join(BASE_DIR, 'job_portal.db')}")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Upload config
UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', os.path.join(BASE_DIR, 'uploads'))
ALLOWED = set([ext.strip().lower() for ext in os.getenv('ALLOWED_EXTENSIONS', 'pdf,doc,docx').split(',')])
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Simple wrapper for flask-login
class UserLogin(UserMixin):
    def __init__(self, user):
        self.user = user
    def get_id(self):
        return str(self.user.id)

@login_manager.user_loader
def load_user(user_id):
    u = User.query.get(int(user_id))
    if u:
        return UserLogin(u)
    return None

@app.before_request
def load_current_user():
    g.user_model = None
    if current_user.is_authenticated:
        u = User.query.get(int(current_user.get_id()))
        g.user_model = u

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED

@app.route('/')
def index():
    # optional search params
    q = request.args.get('q', '').strip()
    location = request.args.get('location', '').strip()
    jobs_query = Job.query.order_by(Job.posted_at.desc())
    if q:
        jobs_query = jobs_query.filter(
            (Job.title.ilike(f"%{q}%")) | (Job.company.ilike(f"%{q}%"))
        )
    if location:
        jobs_query = jobs_query.filter(Job.location.ilike(f"%{location}%"))
    jobs = jobs_query.all()
    return render_template('index.html', jobs=jobs, q=q, location=location)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        if not username or not email or not password:
            flash("Please fill all fields", "warning")
            return redirect(url_for('register'))
        if User.query.filter((User.username==username) | (User.email==email)).first():
            flash("Username or email already taken", "warning")
            return redirect(url_for('register'))
        hashed = generate_password_hash(password)
        user = User(username=username, email=email, password_hash=hashed, is_admin=False)
        db.session.add(user)
        db.session.commit()
        flash("Account created. Please login.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email_or_username = request.form.get('email_or_username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter((User.email==email_or_username) | (User.username==email_or_username)).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(UserLogin(user))
            flash("Logged in successfully.", "success")
            if user.is_admin:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('dashboard'))
        flash("Invalid credentials", "danger")
        return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Logged out", "info")
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    u = User.query.get(int(current_user.get_id()))
    apps = Application.query.filter_by(user_id=u.id).join(Job).order_by(Application.applied_at.desc()).all()
    return render_template('dashboard.html', applications=apps)

@app.route('/job/<int:job_id>', methods=['GET', 'POST'])
def job_detail(job_id):
    job = Job.query.get_or_404(job_id)
    if request.method == 'POST':
        if not current_user.is_authenticated:
            flash("You must login to apply.", "warning")
            return redirect(url_for('login'))
        cover_letter = request.form.get('cover_letter', '').strip()
        file = request.files.get('resume')
        existing = Application.query.filter_by(user_id=int(current_user.get_id()), job_id=job.id).first()
        if existing:
            flash("You already applied to this job.", "info")
            return redirect(url_for('dashboard'))

        filename = None
        if file and file.filename != '':
            if not allowed_file(file.filename):
                flash("Only PDF, DOC, or DOCX files are allowed for Resume.", "danger")
                return redirect(url_for('job_detail', job_id=job.id))
            # create unique filename: userId_jobId_original
            safe = secure_filename(file.filename)
            filename = f"{current_user.get_id()}_{job.id}_{safe}"
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(save_path)

        appn = Application(user_id=int(current_user.get_id()), job_id=job.id, cover_letter=cover_letter, resume_filename=filename)
        db.session.add(appn)
        db.session.commit()
        flash("Applied successfully!", "success")
        return redirect(url_for('dashboard'))
    return render_template('job_detail.html', job=job)

# Admin routes
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email_or_username = request.form.get('email_or_username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter((User.email==email_or_username) | (User.username==email_or_username)).first()
        if user and user.is_admin and check_password_hash(user.password_hash, password):
            login_user(UserLogin(user))
            flash("Admin logged in", "success")
            return redirect(url_for('admin_dashboard'))
        flash("Invalid admin credentials", "danger")
        return redirect(url_for('admin_login'))
    return render_template('admin_login.html')

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    u = User.query.get(int(current_user.get_id()))
    if not u.is_admin:
        flash("Access denied", "danger")
        return redirect(url_for('index'))
    jobs = Job.query.order_by(Job.posted_at.desc()).all()
    return render_template('admin_dashboard.html', jobs=jobs)

@app.route('/admin/post_job', methods=['GET', 'POST'])
@login_required
def post_job():
    u = User.query.get(int(current_user.get_id()))
    if not u.is_admin:
        flash("Access denied", "danger")
        return redirect(url_for('index'))
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        company = request.form.get('company', '').strip()
        location = request.form.get('location', '').strip()
        description = request.form.get('description', '').strip()
        if not title or not company or not description:
            flash("Please fill required fields", "warning")
            return redirect(url_for('post_job'))
        job = Job(title=title, company=company, location=location, description=description)
        db.session.add(job)
        db.session.commit()
        flash("Job posted", "success")
        return redirect(url_for('admin_dashboard'))
    return render_template('post_job.html')

@app.route('/admin/applicants/<int:job_id>')
@login_required
def view_applicants(job_id):
    u = User.query.get(int(current_user.get_id()))
    if not u.is_admin:
        flash("Access denied", "danger")
        return redirect(url_for('index'))
    job = Job.query.get_or_404(job_id)
    applications = Application.query.filter_by(job_id=job.id).join(User).order_by(Application.applied_at.desc()).all()
    return render_template('applicants.html', job=job, applications=applications)

@app.route('/admin/download_resume/<int:application_id>')
@login_required
def download_resume(application_id):
    u = User.query.get(int(current_user.get_id()))
    if not u.is_admin:
        flash("Access denied", "danger")
        return redirect(url_for('index'))
    app_rec = Application.query.get_or_404(application_id)
    if not app_rec.resume_filename:
        flash("No resume uploaded for this application", "warning")
        return redirect(url_for('view_applicants', job_id=app_rec.job_id))
    # send from upload directory
    try:
        return send_from_directory(app.config['UPLOAD_FOLDER'], app_rec.resume_filename, as_attachment=True)
    except FileNotFoundError:
        flash("Resume file not found on server", "danger")
        return redirect(url_for('view_applicants', job_id=app_rec.job_id))

# CLI helper to initialize DB and default admin
@app.cli.command("init-db")
def init_db():
    """Initialize the database and create a default admin (admin/admin)."""
    with app.app_context():
        db.create_all()
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin_user = User(username='admin', email='admin@example.com',
                              password_hash=generate_password_hash('admin'), is_admin=True)
            db.session.add(admin_user)
            db.session.commit()
            print("Created default admin -> username: admin password: admin")
        else:
            print("Admin already exists")
    print("DB initialized.")

if __name__ == '__main__':
    # If running directly, create tables if not present
    with app.app_context():
        db.create_all()
        if not User.query.filter_by(username='admin').first():
            admin_user = User(username='admin', email='admin@example.com',
                              password_hash=generate_password_hash('admin'), is_admin=True)
            db.session.add(admin_user)
            db.session.commit()
            print("Default admin created: admin / admin")
    # debug True for development
    app.run(debug=True)
