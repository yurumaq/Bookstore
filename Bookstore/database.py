from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime, timedelta

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    rentals = db.relationship('Rental', backref='user', lazy=True)

class Book(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    author = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    year = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)          # цена покупки
    rent_price_per_month = db.Column(db.Float, default=0.0)  # цена аренды за месяц
    is_available = db.Column(db.Boolean, default=True)    # доступна ли для заказа
    status = db.Column(db.String(20), default='в наличии') # например: в наличии, нет в наличии, ожидается
    rentals = db.relationship('Rental', backref='book', lazy=True)

class Rental(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    book_id = db.Column(db.Integer, db.ForeignKey('book.id'), nullable=False)
    rent_type = db.Column(db.String(20), nullable=False)  # 'purchase' или 'rent'
    duration_months = db.Column(db.Integer, nullable=True) # для аренды: 0.5 (2 недели), 1, 3
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime, nullable=True)      # дата окончания аренды (если аренда)
    is_active = db.Column(db.Boolean, default=True)
    reminder_sent = db.Column(db.Boolean, default=False)  # флаг отправки напоминания