import os
import pathlib
import re
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from models import db, LostItem, FoundItem


load_dotenv()


UPLOAD_FOLDER = os.getenv('UPLOAD_FOLDER', './static/uploads')
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
MAX_CONTENT_LENGTH = int(os.getenv('MAX_CONTENT_LENGTH', 4 * 1024 * 1024))


app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///lostfound.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = MAX_CONTENT_LENGTH


pathlib.Path(app.config['UPLOAD_FOLDER']).mkdir(parents=True, exist_ok=True)


# initialize DB
db.init_app(app)


# Optional SendGrid
SENDGRID_API_KEY = os.getenv('SENDGRID_API_KEY')
FROM_EMAIL = os.getenv('FROM_EMAIL')
ADMIN_EMAIL = os.getenv('ADMIN_EMAIL')
try:
    from sendgrid import SendGridAPIClient
    from sendgrid.helpers.mail import Mail
    SENDGRID_AVAILABLE = True
except Exception:
    SENDGRID_AVAILABLE = False


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def tokens(text):
    if not text:
        return set()
    toks = re.sub(r'[^a-z0-9\s]', ' ', text.lower()).split()
    return set(toks)


def has_overlap(a, b):
    return len(tokens(a) & tokens(b)) > 0




def send_email(to_email, subject, plain_text):
    if SENDGRID_AVAILABLE and SENDGRID_API_KEY and FROM_EMAIL:
        try:
            sg = SendGridAPIClient(SENDGRID_API_KEY)
            message = Mail(from_email=FROM_EMAIL, to_emails=to_email, subject=subject, plain_text_content=plain_text)
            sg.send(message)
        except Exception as e:
            app.logger.error('SendGrid error: %s', e)
    else:
        app.logger.info('Email (simulated) to %s: %s', to_email, plain_text)


@app.route('/')
def index():
    lost = LostItem.query.order_by(LostItem.created_at.desc()).limit(10).all()
    found = FoundItem.query.order_by(FoundItem.created_at.desc()).limit(10).all()
    return render_template('index.html', lost=lost, found=found)


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


@app.route('/report-lost', methods=['GET', 'POST'])
def report_lost():
    if request.method == 'POST':
        reporter_name = request.form.get('name')
        reporter_email = request.form.get('email')
        title = request.form.get('title')
        description = request.form.get('description')
        location = request.form.get('location')
        keywords = request.form.get('keywords')


        photo = request.files.get('photo')
        filename = None
        if photo and allowed_file(photo.filename):
            filename = secure_filename(f"lost_{int(__import__('time').time())}_" + photo.filename)
            photo.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))


        item = LostItem(reporter_name=reporter_name, reporter_email=reporter_email,
                        title=title, description=description, location=location,
                        keywords=keywords, photo_filename=filename)
        db.session.add(item)
        db.session.commit()

        # attempt to match against available found items
        found_candidates = FoundItem.query.filter(FoundItem.status == 'available').all()
        for f in found_candidates:
            if (has_overlap(f.keywords or '', keywords or '')) or (f.location and location and f.location.lower() == location.lower()):
                subject = f"Possible match for your lost item: {title}"
                text = f"A found item may match your lost item '{title}'. Location: {f.location}.\nFinder: {f.finder_name or 'unknown'}\nPlease contact admin: {ADMIN_EMAIL or 'admin'} to verify."
                if reporter_email:
                    send_email(reporter_email, subject, text)
                if f.finder_email:
                    send_email(f.finder_email, f"Potential claimant for your found item", f"Someone reported a lost item that may match the item you posted: {title}")
                if ADMIN_EMAIL:
                    send_email(ADMIN_EMAIL, 'Match candidate (lost->found)', f"Lost: {title} (by {reporter_name})\nFound: {f.title} (by {f.finder_name})")


        flash('Lost item reported. Admin will verify matches.', 'success')
        return redirect(url_for('index'))


    return render_template('report_lost.html')


@app.route('/post-found', methods=['GET', 'POST'])
def post_found():
    if request.method == 'POST':
        finder_name = request.form.get('name')
        finder_email = request.form.get('email')
        title = request.form.get('title')
        description = request.form.get('description')
        location = request.form.get('location')
        keywords = request.form.get('keywords')

        photo = request.files.get('photo')
        filename = None
        if photo and allowed_file(photo.filename):
            filename = secure_filename(f"found_{int(__import__('time').time())}_" + photo.filename)
            photo.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        item = FoundItem(finder_name=finder_name, finder_email=finder_email,
                        title=title, description=description, location=location,
                        keywords=keywords, photo_filename=filename)
        db.session.add(item)
        db.session.commit()


        # attempt to match against open lost items
        lost_candidates = LostItem.query.filter(LostItem.status == 'open').all()
        for l in lost_candidates:
            if (has_overlap(l.keywords or '', keywords or '')) or (l.location and location and l.location.lower() == location.lower()):
                if l.reporter_email:
                    send_email(l.reporter_email, f"Possible match: found item '{title}'", f"A found item may match your lost item '{l.title}'. Location: {location}.")
                if finder_email:
                    send_email(finder_email, f"Potential claimant for your found item '{title}'", f"Someone reported a lost item that may match the item you found: {l.title}")
                if ADMIN_EMAIL:
                    send_email(ADMIN_EMAIL, 'Match candidate (found->lost)', f"Found: {title} (by {finder_name})\nLost: {l.title} (by {l.reporter_name})")


        flash('Found item posted. Admin will verify matches.', 'success')
        return redirect(url_for('index'))

    return render_template('post_found.html')


@app.route('/admin')
def admin():
    lost = LostItem.query.order_by(LostItem.created_at.desc()).all()
    found = FoundItem.query.order_by(FoundItem.created_at.desc()).all()
    return render_template('admin.html', lost=lost, found=found)


@app.route('/admin/update-status/<kind>/<int:item_id>/<status>')
def admin_update_status(kind, item_id, status):
    if kind == 'lost':
        item = LostItem.query.get_or_404(item_id)
    else:
        item = FoundItem.query.get_or_404(item_id)
    item.status = status
    db.session.commit()
    flash('Status updated.', 'success')
    return redirect(url_for('admin'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=int(os.getenv('PORT', 5000)), debug=(os.getenv('FLASK_ENV')!='production'))


