from flask_sqlalchemy import SQLAlchemy
from datetime import datetime


db = SQLAlchemy()


class LostItem(db.Model):
id = db.Column(db.Integer, primary_key=True)
reporter_name = db.Column(db.String(120))
reporter_email = db.Column(db.String(200))
title = db.Column(db.String(200))
description = db.Column(db.Text)
keywords = db.Column(db.String(500))
location = db.Column(db.String(200))
photo_filename = db.Column(db.String(300))
status = db.Column(db.String(30), default='open')
created_at = db.Column(db.DateTime, default=datetime.utcnow)


class FoundItem(db.Model):
id = db.Column(db.Integer, primary_key=True)
finder_name = db.Column(db.String(120))
finder_email = db.Column(db.String(200))
title = db.Column(db.String(200))
description = db.Column(db.Text)
keywords = db.Column(db.String(500))
location = db.Column(db.String(200))
photo_filename = db.Column(db.String(300))
status = db.Column(db.String(30), default='available')
created_at = db.Column(db.DateTime, default=datetime.utcnow)