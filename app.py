from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_mysqldb import MySQL
import bcrypt
import random
import string
from datetime import datetime, timedelta
import config

app = Flask(__name__)
app.config.from_object(config.Config)

mysql = MySQL(app)

# Helper Functions
def generate_token():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

def calculate_wait_time(service_id):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT COUNT(*) as waiting_count, avg_time_min 
        FROM queue 
        JOIN services ON queue.service_id = services.id 
        WHERE queue.service_id = %s AND queue.status = 'waiting'
    """, (service_id,))
    result = cur.fetchone()
    cur.close()
    
    if result:
        waiting_count = result['waiting_count']
        avg_time = result['avg_time_min']
        # Handle None values for avg_time
        if avg_time is None:
            avg_time = 0
        return waiting_count * avg_time
    return 0

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        phone = request.form['phone']
        
        # Hash password
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        
        cur = mysql.connection.cursor()
        try:
            cur.execute("INSERT INTO users (name, email, password, phone) VALUES (%s, %s, %s, %s)",
                       (name, email, hashed_password, phone))
            mysql.connection.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            mysql.connection.rollback()
            flash('Email already exists!', 'error')
        finally:
            cur.close()
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cur.fetchone()
        cur.close()
        
        if user and bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_email'] = user['email']
            flash('Login successful!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid email or password!', 'error')
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    cur = mysql.connection.cursor()
    
    # Get user's active token
    cur.execute("""
        SELECT q.*, s.name as service_name 
        FROM queue q 
        JOIN services s ON q.service_id = s.id 
        WHERE q.user_id = %s AND q.status = 'waiting'
    """, (user_id,))
    active_token = cur.fetchone()
    
    # Get live queue (last 6 waiting tokens)
    cur.execute("""
        SELECT q.token_number, s.name as service_name, u.name as user_name
        FROM queue q
        JOIN services s ON q.service_id = s.id
        JOIN users u ON q.user_id = u.id
        WHERE q.status = 'waiting'
        ORDER BY q.booked_at ASC
        LIMIT 6
    """)
    live_queue = cur.fetchall()
    
    cur.close()
    
    return render_template('dashboard.html', 
                         active_token=active_token, 
                         live_queue=live_queue)

@app.route('/book_token', methods=['GET', 'POST'])
def book_token():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        # Parse and validate inputs
        try:
            service_id = int(request.form['service_id'])
        except (KeyError, ValueError, TypeError):
            flash('Invalid service selected.', 'error')
            return redirect(url_for('book_token'))

        user_id = session['user_id']

        cur = mysql.connection.cursor()
        try:
            # Ensure the user from session actually exists
            cur.execute("SELECT id FROM users WHERE id = %s", (user_id,))
            if not cur.fetchone():
                # Bad session - user no longer exists
                cur.close()
                session.clear()
                flash('User not found. Please log in again.', 'error')
                return redirect(url_for('login'))

            # Ensure the selected service exists and is active
            cur.execute("SELECT id FROM services WHERE id = %s AND is_active = TRUE", (service_id,))
            if not cur.fetchone():
                cur.close()
                flash('Selected service is not available.', 'error')
                return redirect(url_for('book_token'))

            # Check if user already has active token
            cur.execute("SELECT * FROM queue WHERE user_id = %s AND status = 'waiting'", (user_id,))
            existing_token = cur.fetchone()
            if existing_token:
                cur.close()
                flash('You already have an active token!', 'error')
                return redirect(url_for('dashboard'))

            # Generate token and calculate wait time
            token_number = generate_token()
            wait_time = calculate_wait_time(service_id)

            # Insert new token with proper timestamp columns
            try:
                cur.execute("""
                    INSERT INTO queue (token_number, user_id, service_id, estimated_wait_time, booked_at) 
                    VALUES (%s, %s, %s, %s, NOW())
                """, (token_number, user_id, service_id, wait_time))
                mysql.connection.commit()
            except MySQLdb.IntegrityError as e:
                # Foreign key or other integrity error
                mysql.connection.rollback()
                app.logger.exception('IntegrityError while inserting queue record: %s', e)
                cur.close()
                flash('Could not book token due to a database error. Please try again.', 'error')
                return redirect(url_for('book_token'))

            cur.close()
            flash(f'Token booked successfully! Your token number is {token_number}', 'success')
            return redirect(url_for('dashboard'))
        finally:
            # Ensure cursor is closed in all paths
            try:
                cur.close()
            except Exception:
                pass
    
    # GET request - show services
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM services WHERE is_active = TRUE")
    services = cur.fetchall()
    cur.close()
    
    return render_template('book_token.html', services=services)

@app.route('/queue_status')
def queue_status():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    cur = mysql.connection.cursor()
    
    # Get user's active token with position
    cur.execute("""
        SELECT q.*, s.name as service_name,
        (SELECT COUNT(*) FROM queue q2 
         WHERE q2.service_id = q.service_id 
         AND q2.status = 'waiting' 
         AND q2.booked_at < q.booked_at) as position
        FROM queue q 
        JOIN services s ON q.service_id = s.id 
        WHERE q.user_id = %s AND q.status = 'waiting'
    """, (user_id,))
    active_token = cur.fetchone()
    
    cur.close()
    
    return render_template('queue_status.html', active_token=active_token)

@app.route('/get_queue_updates')
def get_queue_updates():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    cur = mysql.connection.cursor()
    
    # Get live queue
    cur.execute("""
        SELECT q.token_number, s.name as service_name, u.name as user_name
        FROM queue q
        JOIN services s ON q.service_id = s.id
        JOIN users u ON q.user_id = u.id
        WHERE q.status = 'waiting'
        ORDER BY q.booked_at ASC
        LIMIT 6
    """)
    live_queue = cur.fetchall()
    
    cur.close()
    
    return jsonify({'live_queue': live_queue})

@app.route('/get_token_time_remaining')
def get_token_time_remaining():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_id = session['user_id']
    cur = mysql.connection.cursor()
    
    # Get user's active token
    cur.execute("""
        SELECT q.*, s.name as service_name, s.avg_time_min,
        (SELECT COUNT(*) FROM queue q2 
         WHERE q2.service_id = q.service_id 
         AND q2.status = 'waiting' 
         AND q2.booked_at < q.booked_at) as position
        FROM queue q 
        JOIN services s ON q.service_id = s.id 
        WHERE q.user_id = %s AND q.status = 'waiting'
    """, (user_id,))
    active_token = cur.fetchone()
    
    if not active_token:
        cur.close()
        return jsonify({'error': 'No active token'}), 404
    
    # Calculate remaining time
    booked_at = active_token['booked_at']
    avg_time = active_token['avg_time_min'] or 1
    position = active_token['position']
    
    elapsed_seconds = (datetime.now() - booked_at).total_seconds()
    total_seconds = (position * avg_time * 60) + (avg_time * 60)
    remaining_seconds = max(0, total_seconds - elapsed_seconds)
    
    # If token time is expired, update status to expired
    if remaining_seconds <= 0:
        cur.execute("""
            UPDATE queue 
            SET status = 'expired', expired_at = NOW()
            WHERE id = %s AND status = 'waiting'
        """, (active_token['id'],))
        mysql.connection.commit()
        cur.close()
        return jsonify({'error': 'Token expired'}), 200
    
    cur.close()
    
    return jsonify({
        'remaining_seconds': int(remaining_seconds),
        'total_seconds': int(total_seconds),
        'elapsed_seconds': int(elapsed_seconds),
        'token_number': active_token['token_number'],
        'position': position,
        'service_name': active_token['service_name']
    })

@app.route('/cancel_token', methods=['POST'])
def cancel_token():
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_id = session['user_id']
    cur = mysql.connection.cursor()
    
    try:
        # Update token status to cancelled
        cur.execute("""
            UPDATE queue 
            SET status = 'cancelled' 
            WHERE user_id = %s AND status = 'waiting'
        """, (user_id,))
        mysql.connection.commit()
        cur.close()
        
        flash('Token cancelled successfully!', 'success')
        return jsonify({'success': True})
    except Exception as e:
        mysql.connection.rollback()
        cur.close()
        return jsonify({'error': str(e)}), 500

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out successfully!', 'info')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run()




