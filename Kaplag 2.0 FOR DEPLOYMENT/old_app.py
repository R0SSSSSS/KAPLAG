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

load_dotenv()


app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'devkey')

# Upload settings
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}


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

        image_filename = None
        file = request.files.get('image')
        if file and file.filename and allowed_file(file.filename):
            ext = secure_filename(file.filename).rsplit('.', 1)[1].lower()
            image_filename = f"{uuid.uuid4().hex}.{ext}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], image_filename))
        conn = get_db_connection()
        cur = conn.cursor()
        insert_sql = (
        "INSERT INTO items (title, description, category, status, location, reporter_name, reporter_contact, image)"
        " VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"
        )
        cur.execute(insert_sql, (
        title, description, category, status, location, reporter_name, reporter_contact, image_filename
        ))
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
        # mark claimed
        update_sql = 'UPDATE items SET claimed = 1, claimant_name = %s, claimed_at = %s WHERE id = %s'
        cur2 = conn.cursor()
        cur2.execute(update_sql, (claimant_name, datetime.now(), item_id))
        conn.commit()
        cur2.close()
        cur.close()
        conn.close()
        flash('Claim submitted — please contact the reporter to verify.', 'success')
        return redirect(url_for('item_detail', item_id=item_id))
    
    cur.close()
    conn.close()
    return render_template('claim.html', item=item)

# --- Admin routes (simple password-protected session) ---
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        pw = request.form.get('password')
        if pw == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_dashboard'))
        flash('Incorrect password', 'danger')
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('admin_logged_in', None)
    flash('Logged out', 'info')
    return redirect(url_for('index'))

@app.route('/admin')
def admin_dashboard():
    if not session.get('admin_logged_in'):
        return redirect(url_for('admin_login'))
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
        return redirect(url_for('admin_login'))
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute('DELETE FROM items WHERE id = %s', (item_id,))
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

if __name__ == '__main__':
    app.run(debug=True)