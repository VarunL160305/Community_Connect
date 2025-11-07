from flask import Flask, render_template, request, redirect, session, url_for, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os

app = Flask(__name__)
app.secret_key = 'secret-key'
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Ensure upload folder exists
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

# Create admin user if not exists
def create_admin():
    admin_email = 'admin@gmail.com'
    admin_password = 'asdfghjklzxcvbnm'
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS whitelist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            description TEXT,
            time TEXT,
            date TEXT,
            location TEXT,
            image TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    c.execute('SELECT * FROM users WHERE username = ? AND role = ?', (admin_email, 'admin'))
    if not c.fetchone():
        hashed_pw = generate_password_hash(admin_password)
        c.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)', 
                  (admin_email, hashed_pw, 'admin'))
        conn.commit()
        print('[+] Admin created.')
    conn.close()

create_admin()

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        c = conn.cursor()

        c.execute('SELECT * FROM whitelist WHERE email = ?', (email,))
        if not c.fetchone():
            flash('Your email is not authorized to register. Please contact the admin.', 'warning')
            conn.close()
            return redirect(url_for('register'))

        c.execute('SELECT * FROM users WHERE username = ?', (email,))
        if c.fetchone():
            flash('Email already registered.', 'danger')
            conn.close()
            return redirect(url_for('register'))

        hashed_pw = generate_password_hash(password)
        c.execute('INSERT INTO users (username, password, role) VALUES (?, ?, ?)', 
                  (email, hashed_pw, 'member'))
        conn.commit()
        conn.close()
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['username']
        password = request.form['password']

        conn = get_db_connection()
        c = conn.cursor()

        # Fetch user
        c.execute('SELECT * FROM users WHERE username = ?', (email,))
        user = c.fetchone()

        if not user:
            flash('Unauthorized user. Please contact the admin.', 'danger')
            conn.close()
            return redirect('/login')

        # Check whitelist only for members
        if user['role'] == 'member':
            c.execute('SELECT * FROM whitelist WHERE email = ?', (email,))
            whitelisted = c.fetchone()
            if not whitelisted:
                flash('Your email is no longer authorized. Please contact the admin.', 'danger')
                conn.close()
                return redirect('/login')

        # Validate password
        if check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            conn.close()
            if user['role'] == 'admin':
                return redirect('/dashboard')
            else:
                return redirect('/view_services')
        else:
            flash('Invalid username or password.', 'danger')
            conn.close()
            return redirect('/login')

    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'role' not in session or session['role'] != 'admin':
        return redirect('/login')
    conn = get_db_connection()
    services = conn.execute('SELECT * FROM services ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('dashboard.html', services=services)

@app.route('/add_service', methods=['GET', 'POST'])
def add_service():
    if 'role' not in session or session['role'] != 'admin':
        return redirect('/login')

    if request.method == 'POST':
        name = request.form['name']
        description = request.form['description']
        location = request.form['location']
        time = request.form['time']
        date = request.form['date']
        image_file = request.files['image']
        image_filename = None
        if image_file and image_file.filename != '':
            filename = secure_filename(image_file.filename)
            image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_filename = filename

        conn = get_db_connection()
        conn.execute('''
            INSERT INTO services (name, description, time, date, location, image)
            VALUES (?, ?, ?, ?, ?, ?)''', (name, description, time, date, location, image_filename))
        conn.commit()
        conn.close()
        flash('Service added successfully!', 'success')
        return redirect('/dashboard')

    return render_template('add_service.html')

@app.route('/edit_service/<int:id>', methods=['GET', 'POST'])
def edit_service(id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect('/login')

    conn = get_db_connection()
    service = conn.execute('SELECT * FROM services WHERE id = ?', (id,)).fetchone()

    if request.method == 'POST':
        new_desc = request.form['description']
        image_file = request.files['image']
        image_filename = service['image']
        if image_file and image_file.filename != '':
            filename = secure_filename(image_file.filename)
            image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_filename = filename

        conn.execute('''
            UPDATE services SET description = ?, image = ? WHERE id = ?
        ''', (new_desc, image_filename, id))
        conn.commit()
        conn.close()
        flash('Service updated.', 'success')
        return redirect('/dashboard')

    return render_template('edit_service.html', service=service)

@app.route('/view_services')
def view_services():
    if 'role' not in session or session['role'] not in ['member', 'admin']:
        return redirect('/login')
    conn = get_db_connection()
    services = conn.execute('SELECT * FROM services ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('view_service.html', services=services)

@app.route('/change_password', methods=['GET', 'POST'])
def change_password():


    if request.method == 'POST':
        username = request.form['username']  # Get from session
        old_password = request.form['old_password']
        new_password = request.form['new_password']
        confirm_password = request.form['confirm_password']

        conn = get_db_connection()
        c = conn.cursor()
        c.execute('SELECT * FROM users WHERE username = ?', (username,))
        user = c.fetchone()

        if not user:
            flash('Unauthorized user. Please contact admin.', 'danger')

        elif not check_password_hash(user['password'], old_password):
            flash('Old password is incorrect.', 'danger')

        elif old_password == new_password:
            flash('New password must be different from the old password.', 'warning')

        elif new_password != confirm_password:
            flash('New password and confirm password do not match.', 'warning')

        else:
            hashed_pw = generate_password_hash(new_password)
            c.execute('UPDATE users SET password = ? WHERE username = ?', (hashed_pw, username))
            conn.commit()
            flash('Password changed successfully. Please login again.', 'success')
            conn.close()
            session.clear()  # Logout after password change
            return redirect('/login')

        conn.close()

    return render_template('change_password.html')

@app.route('/whitelist', methods=['GET', 'POST'])
def whitelist():
    if 'role' not in session or session['role'] != 'admin':
        return redirect('/login')

    conn = get_db_connection()
    if request.method == 'POST':
        email = request.form['email']
        if email:
            try:
                conn.execute('INSERT INTO whitelist (email) VALUES (?)', (email,))
                conn.commit()
                flash(f'Email {email} added to whitelist.', 'success')
            except sqlite3.IntegrityError:
                flash('This email is already whitelisted.', 'warning')
    emails = conn.execute('SELECT * FROM whitelist').fetchall()
    conn.close()
    return render_template('whitelist.html', emails=emails)

@app.route('/delete_whitelist/<int:id>', methods=['POST'])
def delete_whitelist(id):
    if 'role' not in session or session['role'] != 'admin':
        return redirect('/login')

    conn = get_db_connection()
    conn.execute('DELETE FROM whitelist WHERE id = ?', (id,))
    conn.commit()
    conn.close()
    flash('Access revoked for the selected email.', 'success')
    return redirect('/whitelist')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

if __name__ == '__main__':
    app.run(debug=True)
