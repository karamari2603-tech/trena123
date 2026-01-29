from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import timedelta

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SECRET_KEY'] = 'your-secret-key-change-this-in-production'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)
    stats = db.Column(db.String(1024), default='')
    created_at = db.Column(db.DateTime, default=db.func.current_timestamp())
    
    def __repr__(self):
        return f'<User {self.username}>'

def create_db():
    with app.app_context():
        db.create_all()
        # Создаем тестового пользователя если база пуста
        if not User.query.first():
            test_user = User(
                username='test',
                password_hash=generate_password_hash('test123')
            )
            db.session.add(test_user)
            db.session.commit()
            print("Создан тестовый пользователь: test/test123")

@app.before_request
def make_session_permanent():
    session.permanent = True
    app.permanent_session_lifetime = timedelta(days=7)

# Главная страница
@app.route('/', methods=['GET'])
def index():
    user = None
    stats = None
    user_id = session.get('user_id')
    if user_id:
        user = User.query.get(user_id)
        if user:
            stats = user.stats
        else:
            session.pop('user_id', None)
    return render_template('index.html', user=user, stats=stats)

# Страница логина
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    
    # POST запрос
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    
    if not username or not password:
        flash('Заполните все поля', 'error')
        return render_template('login.html')
    
    user = User.query.filter_by(username=username).first()
    if user and check_password_hash(user.password_hash, password):
        session['user_id'] = user.id
        flash(f'Добро пожаловать, {username}!', 'success')
        return redirect(url_for('index'))
    
    flash('Неверное имя пользователя или пароль', 'error')
    return render_template('login.html')

# Выход
@app.route('/logout', methods=['POST'])
def logout():
    session.pop('user_id', None)
    flash('Вы успешно вышли из системы', 'success')
    return redirect(url_for('index'))

# Сохранение статистики
@app.route('/save_stats', methods=['POST'])
def save_stats():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'ok': False, 'error': 'Требуется авторизация'}), 401
    
    user = User.query.get(user_id)
    if not user:
        session.pop('user_id', None)
        return jsonify({'ok': False, 'error': 'Пользователь не найден'}), 404
    
    try:
        if request.is_json:
            data = request.get_json()
            stats = data.get('stats', '')
        else:
            stats = request.form.get('stats', '')
        
        # Проверяем JSON валидность
        if stats.strip().startswith('{'):
            import json
            try:
                json.loads(stats)  # Проверка валидности JSON
            except json.JSONDecodeError:
                return jsonify({'ok': False, 'error': 'Неверный формат JSON'}), 400
        
        user.stats = stats
        db.session.commit()
        return jsonify({'ok': True, 'message': 'Статистика сохранена'})
    
    except Exception as e:
        db.session.rollback()
        return jsonify({'ok': False, 'error': str(e)}), 500

# Регистрация
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')
      # POST запрос
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    
    if not username or not password:
        flash('Заполните все поля', 'error')
        return render_template('register.html')
    
    if len(username) < 3:
        flash('Имя пользователя должно содержать минимум 3 символа', 'error')
        return render_template('register.html')
    
    if len(password) < 6:
        flash('Пароль должен содержать минимум 6 символов', 'error')
        return render_template('register.html')
    
    # Проверка существования пользователя
    if User.query.filter_by(username=username).first():
        flash('Пользователь с таким именем уже существует', 'error')
        return render_template('register.html')
    
    try:
        user = User(
            username=username,
            password_hash=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        
        session['user_id'] = user.id
        flash(f'Регистрация успешна! Добро пожаловать, {username}!', 'success')
        return redirect(url_for('index'))
    
    except Exception as e:
        db.session.rollback()
        flash(f'Ошибка при регистрации: {str(e)}', 'error')
        return render_template('register.html')

# API для получения статистики
@app.route('/api/stats', methods=['GET'])
def get_stats():
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': 'Требуется авторизация'}), 401
    
    user = User.query.get(user_id)
    if not user:
        return jsonify({'error': 'Пользователь не найден'}), 404
    
    return jsonify({
        'username': user.username,
        'stats': user.stats,
        'created_at': user.created_at.isoformat() if user.created_at else None
    })

# Обработчик ошибок
@app.errorhandler(404)
def not_found_error(error):
    return render_template('index.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('index.html'), 500

if name == '__main__':
    create_db()
    app.run(debug=True, host='0.0.0.0', port=5000)
