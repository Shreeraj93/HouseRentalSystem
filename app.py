import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
import sqlite3

app = Flask(__name__)
app.secret_key = 'secret123'
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'img')
app.config['ALLOWED_IMAGE_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}

if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

def get_db():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn

def create_tables():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT UNIQUE,
        password TEXT
    )
    ''')

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS houses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        address TEXT,
        price TEXT,
        image TEXT
    )
    ''')

    # Ensure we have a `details` column for richer house information.
    cursor.execute("PRAGMA table_info('houses')")
    cols = [row[1] for row in cursor.fetchall()]
    if 'details' not in cols:
        cursor.execute("ALTER TABLE houses ADD COLUMN details TEXT")

    cursor.execute('''
    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        phone TEXT,
        house_type TEXT,
        location TEXT,
        payment TEXT
    )
    ''')

    cursor.execute('SELECT COUNT(*) FROM houses')
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            'INSERT INTO houses (name, address, price, image) VALUES (?, ?, ?, ?)',
            [
                ('Vittal Krupa', 'A.M College Near, Hadapshar', '₹60,000', 'img/am colloege.jpeg'),
                ('Sai Hostel', 'Bhekarinagar', '₹3,500', 'img/sai hosel.jpeg'),
                ('Jannat', 'Hadapshar', '₹50,000', 'img/jannat.jpeg'),
                ('Devil Hunt', 'Ganganagar', '₹45,000', 'img/devil hunt.jpeg')
            ]
        )

    conn.commit()
    conn.close()

create_tables()



@app.route('/')
def home():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM houses')
    houses_list = cursor.fetchall()
    conn.close()
    return render_template('index.html', houses=houses_list)

@app.route('/houses')
def houses():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM houses')
    houses_list = cursor.fetchall()
    conn.close()
    return render_template('houses.html', houses=houses_list)


@app.route('/house/delete/<int:house_id>', methods=['POST'])
def delete_house(house_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT image FROM houses WHERE id = ?', (house_id,))
    house = cursor.fetchone()
    if not house:
        conn.close()
        flash('House not found.', 'error')
        return redirect(url_for('houses'))

    image_path = house['image']
    if image_path:
        filename = os.path.basename(image_path)
        full_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        if os.path.exists(full_path):
            try:
                os.remove(full_path)
            except OSError:
                pass

    cursor.execute('DELETE FROM houses WHERE id = ?', (house_id,))
    conn.commit()
    conn.close()
    flash('House deleted successfully.', 'success')
    return redirect(url_for('houses'))


@app.route('/admin/add_house', methods=['GET', 'POST'])
def admin_add_house():
    # Simple add-house view. In production restrict to admins only.
    if request.method == 'POST':
        name = request.form.get('name')
        address = request.form.get('address')
        price = request.form.get('price')
        details = request.form.get('details')
        image = request.form.get('image', '').strip()

        image_file = request.files.get('image_file')
        if image_file and image_file.filename:
            filename = secure_filename(image_file.filename)
            extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
            if extension in app.config['ALLOWED_IMAGE_EXTENSIONS']:
                image_path = f"img/{filename}"
                image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                image = image_path
            else:
                flash('Invalid image format. Use PNG, JPG, JPEG, or GIF.', 'error')
                return render_template('admin_add_house.html')

        if not image:
            flash('Please provide a house image or upload a file.', 'error')
            return render_template('admin_add_house.html')

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO houses (name, address, price, image, details) VALUES (?, ?, ?, ?, ?)',
            (name, address, price, image, details)
        )
        conn.commit()
        conn.close()
        flash('House added successfully.', 'success')
        return redirect(url_for('houses'))

    return render_template('admin_add_house.html')


@app.route('/house/<int:house_id>')
def house_detail(house_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM houses WHERE id = ?', (house_id,))
    house = cursor.fetchone()
    conn.close()
    if not house:
        return redirect(url_for('houses'))
    return render_template('house_detail.html', house=house)



@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute(
                'INSERT INTO users (name, email, password) VALUES (?, ?, ?)',
                (name, email, password)
            )
            conn.commit()
            flash('Account created successfully. Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('An account with that email already exists.', 'error')
        finally:
            conn.close()

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT name, email FROM users WHERE email = ? AND password = ?',
            (email, password)
        )
        user = cursor.fetchone()
        conn.close()

        if user:
            session['user_email'] = user['email']
            session['user_name'] = user['name']
            return redirect(url_for('home'))
        flash('Invalid email or password.', 'error')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.pop('user_email', None)
    session.pop('user_name', None)
    return redirect('/')



@app.route('/booking', methods=['GET','POST'])
def booking():

    if 'user_email' not in session:
        return redirect('/login')

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM houses')
    houses_list = cursor.fetchall()
    conn.close()

    selected_house = request.args.get('house', '')

    if request.method == 'POST':
        name = request.form['name']
        phone = request.form['phone']
        house_type = request.form['house_type']
        location = request.form['location']
        payment = request.form['payment']

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO bookings (name, phone, house_type, location, payment) VALUES (?, ?, ?, ?, ?)',
            (name, phone, house_type, location, payment)
        )
        conn.commit()
        conn.close()

        return redirect('/success')

    return render_template('booking.html', houses=houses_list, selected_house=selected_house)



@app.route('/success')
def success():
    return render_template('success.html')


if __name__ == '__main__':
    app.run(debug=True)