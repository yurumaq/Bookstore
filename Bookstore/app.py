from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from database import db, User, Book, Rental
from datetime import datetime, timedelta
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bookstore.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ---------- Вспомогательные функции ----------
def get_rental_end_date(duration_months):
    """Возвращает дату окончания аренды в зависимости от срока (месяцы, 0.5 = 2 недели)"""
    days = int(duration_months * 30)  # приблизительно
    return datetime.utcnow() + timedelta(days=days)

# ---------- Маршруты для пользователей ----------
@app.route('/')
def index():
    # Сортировка
    sort_by = request.args.get('sort', 'title')  # title, author, year, category
    category_filter = request.args.get('category', '')
    author_filter = request.args.get('author', '')
    year_filter = request.args.get('year', '')

    query = Book.query
    if category_filter:
        query = query.filter_by(category=category_filter)
    if author_filter:
        query = query.filter_by(author=author_filter)
    if year_filter:
        try:
            query = query.filter_by(year=int(year_filter))
        except:
            pass

    if sort_by == 'author':
        query = query.order_by(Book.author)
    elif sort_by == 'year':
        query = query.order_by(Book.year.desc())
    elif sort_by == 'category':
        query = query.order_by(Book.category)
    else:
        query = query.order_by(Book.title)

    books = query.all()

    # Получить все категории, авторы, годы для фильтров
    categories = db.session.query(Book.category).distinct().all()
    authors = db.session.query(Book.author).distinct().all()
    years = db.session.query(Book.year).distinct().order_by(Book.year.desc()).all()

    return render_template('index.html', 
                           books=books, 
                           categories=[c[0] for c in categories],
                           authors=[a[0] for a in authors],
                           years=[y[0] for y in years],
                           current_filters={'category': category_filter, 'author': author_filter, 'year': year_filter, 'sort': sort_by})

@app.route('/book/<int:book_id>')
def book_detail(book_id):
    book = Book.query.get_or_404(book_id)
    return render_template('book_detail.html', book=book)

@app.route('/cart')
@login_required
def cart():
    # Получаем все аренды текущего пользователя, которые активны (аренда) или покупки
    active_rentals = Rental.query.filter_by(user_id=current_user.id, is_active=True, rent_type='rent').all()
    purchases = Rental.query.filter_by(user_id=current_user.id, rent_type='purchase').all()
    now = datetime.utcnow()
    return render_template('cart.html', active_rentals=active_rentals, purchases=purchases, now=now)

@app.route('/rent/<int:book_id>', methods=['POST'])
@login_required
def rent_book(book_id):
    book = Book.query.get_or_404(book_id)
    if not book.is_available:
        flash('Книга временно недоступна.', 'danger')
        return redirect(url_for('index'))

    rent_type = request.form.get('rent_type')  # 'purchase' или 'rent'
    duration = request.form.get('duration')    # '0.5', '1', '3' (месяцы) для аренды

    if rent_type == 'purchase':
        # Покупка: создаем запись без даты окончания
        rental = Rental(user_id=current_user.id, book_id=book.id, rent_type='purchase', is_active=False)
        db.session.add(rental)
        # Можно уменьшить количество доступных книг, но для простоты пометим как недоступную
        book.is_available = False
        flash(f'Книга "{book.title}" куплена!', 'success')
    else:
        # Аренда
        if not duration:
            flash('Выберите срок аренды.', 'danger')
            return redirect(url_for('book_detail', book_id=book.id))
        duration_months = float(duration)
        end_date = get_rental_end_date(duration_months)
        rental = Rental(user_id=current_user.id, book_id=book.id, rent_type='rent', 
                        duration_months=duration_months, end_date=end_date, is_active=True)
        db.session.add(rental)
        book.is_available = False
        flash(f'Книга "{book.title}" арендована до {end_date.strftime("%d.%m.%Y")}', 'success')

    db.session.commit()
    return redirect(url_for('index'))

# ---------- Аутентификация ----------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('index'))
        flash('Неверное имя пользователя или пароль', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Имя пользователя уже занято', 'danger')
        elif User.query.filter_by(email=email).first():
            flash('Email уже зарегистрирован', 'danger')
        else:
            hashed = generate_password_hash(password)
            # Первый зарегистрированный пользователь становится админом (для удобства)
            is_admin = (User.query.count() == 0)
            user = User(username=username, email=email, password=hashed, is_admin=is_admin)
            db.session.add(user)
            db.session.commit()
            flash('Регистрация успешна! Теперь войдите.', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# ---------- Административные маршруты ----------
@app.route('/admin')
@login_required
def admin_panel():
    if not current_user.is_admin:
        flash('Доступ запрещен', 'danger')
        return redirect(url_for('index'))
    books = Book.query.all()
    return render_template('admin.html', books=books)

@app.route('/admin/book/add', methods=['GET', 'POST'])
@login_required
def admin_add_book():
    if not current_user.is_admin:
        flash('Доступ запрещен', 'danger')
        return redirect(url_for('index'))
    if request.method == 'POST':
        title = request.form['title']
        author = request.form['author']
        category = request.form['category']
        year = int(request.form['year'])
        price = float(request.form['price'])
        rent_price = float(request.form['rent_price'])
        is_available = 'is_available' in request.form
        status = request.form['status']
        book = Book(title=title, author=author, category=category, year=year,
                    price=price, rent_price_per_month=rent_price, 
                    is_available=is_available, status=status)
        db.session.add(book)
        db.session.commit()
        flash('Книга добавлена', 'success')
        return redirect(url_for('admin_panel'))
    return render_template('admin_book_form.html', book=None)

@app.route('/admin/book/edit/<int:book_id>', methods=['GET', 'POST'])
@login_required
def admin_edit_book(book_id):
    if not current_user.is_admin:
        flash('Доступ запрещен', 'danger')
        return redirect(url_for('index'))
    book = Book.query.get_or_404(book_id)
    if request.method == 'POST':
        book.title = request.form['title']
        book.author = request.form['author']
        book.category = request.form['category']
        book.year = int(request.form['year'])
        book.price = float(request.form['price'])
        book.rent_price_per_month = float(request.form['rent_price'])
        book.is_available = 'is_available' in request.form
        book.status = request.form['status']
        db.session.commit()
        flash('Книга обновлена', 'success')
        return redirect(url_for('admin_panel'))
    return render_template('admin_book_form.html', book=book)

@app.route('/admin/book/delete/<int:book_id>')
@login_required
def admin_delete_book(book_id):
    if not current_user.is_admin:
        flash('Доступ запрещен', 'danger')
        return redirect(url_for('index'))
    book = Book.query.get_or_404(book_id)
    db.session.delete(book)
    db.session.commit()
    flash('Книга удалена', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/rentals')
@login_required
def admin_rentals():
    if not current_user.is_admin:
        flash('Доступ запрещен', 'danger')
        return redirect(url_for('index'))
    # Все активные аренды
    rentals = Rental.query.filter_by(is_active=True).all()
    # Помечаем просроченные (end_date < now)
    now = datetime.utcnow()
    overdue = []
    for r in rentals:
        if r.end_date and r.end_date < now:
            overdue.append(r)
    # Отправка напоминаний (автоматически) - просто меняем флаг reminder_sent, в реальности отправить email
    for r in overdue:
        if not r.reminder_sent:
            r.reminder_sent = True
            # Здесь можно вызвать функцию отправки email
            # send_reminder_email(r.user.email, r.book.title, r.end_date)
    db.session.commit()
    return render_template('admin_rentals.html', rentals=rentals, overdue=overdue)

# ---------- Инициализация БД ----------
with app.app_context():
    db.create_all()
    # Добавить тестовые книги, если их нет
    if Book.query.count() == 0:
        test_books = [
            Book(title='Война и мир', author='Лев Толстой', category='Роман', year=1869, price=500, rent_price_per_month=100, status='в наличии'),
            Book(title='Преступление и наказание', author='Федор Достоевский', category='Роман', year=1866, price=450, rent_price_per_month=90, status='в наличии'),
            Book(title='Мастер и Маргарита', author='Михаил Булгаков', category='Роман', year=1967, price=600, rent_price_per_month=120, status='в наличии'),
            Book(title='1984', author='Джордж Оруэлл', category='Фантастика', year=1949, price=350, rent_price_per_month=70, status='в наличии'),
        ]
        db.session.bulk_save_objects(test_books)
        db.session.commit()

if __name__ == '__main__':
    app.run(debug=True)