import os
import uuid
from datetime import datetime
from flask import (
Flask, render_template, request, redirect, url_for,
flash, send_from_directory, session
)
from werkzeug.utils import secure_filename
import mysql.connector
from dotenv import load_dotenv
from flask_mail import Mail, Message
from werkzeug.security import generate_password_hash, check_password_hash


load_dotenv()


app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'devkey')


# Upload settings
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}

# mail 
app.config['MAIL_SERVER'] = os.getenv("MAIL_SERVER")
app.config['MAIL_PORT'] = int(os.getenv("MAIL_PORT"))
app.config['MAIL_USE_TLS'] = os.getenv("MAIL_USE_TLS") == "True"
app.config['MAIL_USE_SSL'] = os.getenv("MAIL_USE_SSL") == "True"
app.config['MAIL_USERNAME'] = os.getenv("MAIL_USERNAME")
app.config['MAIL_PASSWORD'] = os.getenv("MAIL_PASSWORD")
app.config['MAIL_DEFAULT_SENDER'] = os.getenv("MAIL_USERNAME")
mail = Mail(app)

# DB config from env
DB_CONFIG = {
'host': os.getenv('DB_HOST', 'localhost'),
'user': os.getenv('DB_USER', 'root'),
'password': os.getenv('DB_PASSWORD', ''),
'database': os.getenv('DB_NAME', 'lostfound'),
'port': int(os.getenv('DB_PORT', 3306)),
'autocommit': True
}

ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'admin123')
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME', 'admin')

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def get_db_connection():
    conn = mysql.connector.connect(
        host=DB_CONFIG['host'],
        user=DB_CONFIG['user'],
        password=DB_CONFIG['password'],
        database=DB_CONFIG['database'],
        port=DB_CONFIG['port']
    )
    return conn

@app.route('/')
def index():
    status = request.args.get('status') # 'lost' or 'found' or None
    q = request.args.get('q')
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    base_sql = "SELECT * FROM items WHERE claimed = 0"
    params = []
    if status in ('lost', 'found'):
        base_sql += " AND status = %s"
        params.append(status)
    if q:
        base_sql += " AND (title LIKE %s OR description LIKE %s OR location LIKE %s)"
        like_q = f"%{q}%"
        params.extend([like_q, like_q, like_q])
    base_sql += " ORDER BY reported_at DESC"
    cur.execute(base_sql, params)
    items = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('index.html', items=items, status=status, q=q)

@app.before_request
def require_login():
    # Routes that DO NOT require login
    open_routes = [
        'login',
        'register',
        'profile',
        'static',   # allow static files
        'uploaded_file' 
    ]

    # Allow admin login page
    if request.endpoint in open_routes:
        return

    # Allow admin URLs to work with their own login system
    if request.path.startswith('/admin'):
        return

    # If user is NOT logged in, redirect to login
    if not session.get('user_id'):
        return redirect(url_for('login'))

@app.route('/profile')
def profile():
    if not session.get('user_id'):
        return redirect(url_for('login'))

    user_id = session['user_id']

    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    # Only show items reported by this user and not yet claimed
    cur.execute("""
        SELECT * FROM items 
        WHERE user_id = %s AND claimed = 0
        ORDER BY reported_at DESC
    """, (user_id,))
    posts = cur.fetchall()
    cur.close()
    conn.close()

    return render_template('profile.html', posts=posts)

@app.route('/report', methods=['GET', 'POST'])
def report():
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        category = request.form.get('category')
        status = request.form.get('status') or 'lost'
        location = request.form.get('location')
        reporter_name = request.form.get('reporter_name')
        reporter_contact = request.form.get('reporter_contact')
        user_id = session.get('user_id')

        image_filename = None
        file = request.files.get('image')
        if file and file.filename and allowed_file(file.filename):
            ext = secure_filename(file.filename).rsplit('.', 1)[1].lower()
            image_filename = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
        conn = get_db_connection()
        cur = conn.cursor()
        insert_sql = (
        "INSERT INTO items (title, description, category, status, location, reporter_name, reporter_contact, image, user_id)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)"
        )
        cur.execute(insert_sql, (
        title, description, category, status, location, reporter_name, reporter_contact, image_filename, user_id
        ))
        msg = Message(
            "Lost & Found Report Submitted",
            recipients=[reporter_contact]  # if email
        )
        msg.body = f"""
        Hello {reporter_name},

        Your {status.upper()} item "{title}" has been recorded.
        We will notify you if a possible match is found.

        Thank you!
        """
        mail.send(msg)

        #=== LOG ACTION === 
        log_action("Reported item", reporter_name)

        
        conn.commit()
        cur.close()
        conn.close()
        flash('Report submitted — thank you!', 'success')
        return redirect(url_for('index'))
    
    return render_template('report.html')

@app.route('/item/<int:item_id>')
def item_detail(item_id):
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute('SELECT * FROM items WHERE id = %s', (item_id,))
    item = cur.fetchone()
    cur.close()
    conn.close()
    if not item:
        flash('Item not found', 'warning')
        return redirect(url_for('index'))
    return render_template('item.html', item=item)

@app.route('/claim/<int:item_id>', methods=['GET', 'POST'])
def claim(item_id):
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute('SELECT * FROM items WHERE id = %s', (item_id,))
    item = cur.fetchone()
    if not item:
        cur.close()
        conn.close()
        flash('Item not found', 'warning')
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        claimant_name = request.form.get('claimant_name')
        if not claimant_name:
            flash('Please enter your name to claim this item.', 'warning')
            cur.close()
            conn.close()
            return redirect(url_for('claim', item_id=item_id))
        
        # mark claimed
        update_sql = 'UPDATE items SET claimed = 1, claimant_name = %s, claimed_at = %s WHERE id = %s'
        cur2 = conn.cursor()
        cur2.execute(update_sql, (claimant_name, datetime.now(), item_id))
        conn.commit()
        cur2.close()

        # send email to reporter
        msg = Message(
            "Someone claimed your item",
            recipients=[item['reporter_contact']]
        )
        msg.body = f"""
        Hello {item['reporter_name']},

        Someone named {claimant_name} is claiming your item "{item['title']}".

        Please contact them to verify ownership.

        Thank you!
        """
        mail.send(msg)

        #=== LOG ACTION ===
        log_action("Item claimed", claimant_name, item_id=item_id)
        
        
        cur.close()
        conn.close()
        flash('Claim submitted — please contact the reporter to verify.', 'success')
        return redirect(url_for('item_detail', item_id=item_id))

    # GET request: show the claim form
    cur.close()
    conn.close()
    return render_template('claim.html', item=item)


# --- Admin routes (simple password-protected session) ---
@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('Logged out', 'info')
    return redirect(url_for('index'))

@app.route('/admin')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('login'))
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute('SELECT * FROM items ORDER BY reported_at DESC')
    items = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('admin_dashboard.html', items=items)

@app.route('/admin/delete/<int:item_id>', methods=['POST'])
def admin_delete(item_id):
    if not session.get('admin_logged_in'):
        return redirect(url_for('login'))
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('DELETE FROM items WHERE id = %s', (item_id,))
    #=== LOG ACTION ===s
    log_action("Admin deleted item", "ADMIN", item_id)
    conn.commit()
    cur.close()
    conn.close()
    flash('Item deleted', 'info')
    return redirect(url_for('admin_dashboard'))


# Serve uploaded images (Flask static configuration normally serves these)
@app.route('/uploads/<path:filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Portfolio / Contact page
@app.route('/portfolio')
def portfolio():
    return render_template('contact.html')

# Admin selection page
@app.route('/choose_admin')
def choose_admin():
    return render_template('admin_selection.html')

@app.route('/admin1_help')
def admin1_help():
    return render_template('contact.html')

@app.route('/admin2_help')
def admin2_help():
    return render_template('contact2.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = generate_password_hash(request.form['password'])

        conn = get_db_connection()
        cur = conn.cursor()

        try:
            cur.execute("INSERT INTO users (name, email, password_hash) VALUES (%s, %s, %s)",
                        (name, email, password))
            conn.commit()
            flash("Account created! You can now log in.", "success")
        except:
            flash("Email already exists.", "danger")

        cur.close()
        conn.close()
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email_or_username = request.form['email']
        password = request.form['password']

        # 1. Check if logging in as ADMIN
        if email_or_username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            flash("Admin login successful!", "success")
            return redirect(url_for('admin_dashboard'))

        # 2. Check regular USER login
        conn = get_db_connection()
        cur = conn.cursor(dictionary=True)
        cur.execute("SELECT * FROM users WHERE email = %s", (email_or_username,))
        user = cur.fetchone()
        cur.close()
        conn.close()

        if user and check_password_hash(user['password_hash'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            flash("Logged in successfully!", "success")
            return redirect(url_for('index'))
        else:
            flash("Invalid login credentials.", "danger")

    return render_template('login.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            flash("Admin login successful!", "success")
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Invalid admin credentials.", "danger")

    return render_template('admin_login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out.", "info")
    return redirect(url_for('index'))

@app.route('/admin/logs')
def admin_logs():
    if not session.get('admin_logged_in'):
        return redirect(url_for('login'))
    conn = get_db_connection()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT * FROM logs ORDER BY timestamp DESC")
    logs = cur.fetchall()
    cur.close()
    conn.close()
    return render_template('admin_logs.html', logs=logs)


def log_action(action, user, item_id=None):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO logs (action, user, item_id) VALUES (%s, %s, %s)",
                (action, user, item_id))
    conn.commit()
    cur.close()
    conn.close()


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=5000)