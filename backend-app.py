# Workstation Health Monitor - Flask Backend
# Advanced AI features with data persistence

from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime, timedelta
import sqlite3
import json
import os

app = Flask(__name__)
CORS(app)  # Enable CORS for frontend communication

# Database setup
DATABASE = 'health_monitor.db'

def get_db():
    """Connect to SQLite database"""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database tables"""
    conn = get_db()
    cursor = conn.cursor()
    
    # Sessions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            start_time TIMESTAMP NOT NULL,
            end_time TIMESTAMP,
            total_work_time INTEGER DEFAULT 0,
            total_break_time INTEGER DEFAULT 0,
            total_blinks INTEGER DEFAULT 0,
            avg_posture_score REAL DEFAULT 100,
            eye_strain_alerts INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Blink events table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS blink_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            blink_rate INTEGER,
            eye_strain_level TEXT,
            FOREIGN KEY (session_id) REFERENCES sessions (id)
        )
    ''')
    
    # Posture events table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS posture_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            posture_score INTEGER,
            head_tilt REAL,
            distance_score INTEGER,
            FOREIGN KEY (session_id) REFERENCES sessions (id)
        )
    ''')
    
    # Break reminders table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS break_reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            reminder_type TEXT,
            acknowledged BOOLEAN DEFAULT 0,
            FOREIGN KEY (session_id) REFERENCES sessions (id)
        )
    ''')
    
    conn.commit()
    conn.close()

# Initialize database on startup
init_db()

# ==================== API ENDPOINTS ====================

@app.route('/api/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat()
    })

@app.route('/api/session/start', methods=['POST'])
def start_session():
    """Start a new monitoring session"""
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO sessions (start_time)
        VALUES (?)
    ''', (datetime.now(),))
    
    session_id = cursor.lastrowid
    conn.commit()
    conn.close()
    
    return jsonify({
        'session_id': session_id,
        'start_time': datetime.now().isoformat()
    })

@app.route('/api/session/end/<int:session_id>', methods=['POST'])
def end_session(session_id):
    """End a monitoring session"""
    data = request.json
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        UPDATE sessions
        SET end_time = ?,
            total_work_time = ?,
            total_break_time = ?,
            total_blinks = ?,
            avg_posture_score = ?,
            eye_strain_alerts = ?
        WHERE id = ?
    ''', (
        datetime.now(),
        data.get('total_work_time', 0),
        data.get('total_break_time', 0),
        data.get('total_blinks', 0),
        data.get('avg_posture_score', 100),
        data.get('eye_strain_alerts', 0),
        session_id
    ))
    
    conn.commit()
    conn.close()
    
    return jsonify({'status': 'success', 'session_id': session_id})

@app.route('/api/blink', methods=['POST'])
def log_blink():
    """Log blink event"""
    data = request.json
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO blink_events (session_id, timestamp, blink_rate, eye_strain_level)
        VALUES (?, ?, ?, ?)
    ''', (
        data['session_id'],
        datetime.now(),
        data.get('blink_rate', 0),
        data.get('eye_strain_level', 'Low')
    ))
    
    conn.commit()
    conn.close()
    
    return jsonify({'status': 'success'})

@app.route('/api/posture', methods=['POST'])
def log_posture():
    """Log posture event"""
    data = request.json
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO posture_events (session_id, timestamp, posture_score, head_tilt, distance_score)
        VALUES (?, ?, ?, ?, ?)
    ''', (
        data['session_id'],
        datetime.now(),
        data.get('posture_score', 100),
        data.get('head_tilt', 0),
        data.get('distance_score', 100)
    ))
    
    conn.commit()
    conn.close()
    
    return jsonify({'status': 'success'})

@app.route('/api/break', methods=['POST'])
def log_break_reminder():
    """Log break reminder"""
    data = request.json
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        INSERT INTO break_reminders (session_id, timestamp, reminder_type, acknowledged)
        VALUES (?, ?, ?, ?)
    ''', (
        data['session_id'],
        datetime.now(),
        data.get('reminder_type', 'work_break'),
        data.get('acknowledged', False)
    ))
    
    conn.commit()
    conn.close()
    
    return jsonify({'status': 'success'})

@app.route('/api/analytics/daily', methods=['GET'])
def get_daily_analytics():
    """Get daily analytics"""
    date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Get sessions for the day
    cursor.execute('''
        SELECT 
            COUNT(*) as total_sessions,
            SUM(total_work_time) as total_work_time,
            SUM(total_break_time) as total_break_time,
            SUM(total_blinks) as total_blinks,
            AVG(avg_posture_score) as avg_posture_score,
            SUM(eye_strain_alerts) as total_eye_strain_alerts
        FROM sessions
        WHERE DATE(start_time) = ?
    ''', (date,))
    
    stats = dict(cursor.fetchone())
    
    # Get hourly blink rates
    cursor.execute('''
        SELECT 
            strftime('%H', timestamp) as hour,
            AVG(blink_rate) as avg_blink_rate
        FROM blink_events
        WHERE DATE(timestamp) = ?
        GROUP BY hour
        ORDER BY hour
    ''', (date,))
    
    hourly_blinks = [dict(row) for row in cursor.fetchall()]
    
    # Get posture trend
    cursor.execute('''
        SELECT 
            strftime('%H', timestamp) as hour,
            AVG(posture_score) as avg_posture_score
        FROM posture_events
        WHERE DATE(timestamp) = ?
        GROUP BY hour
        ORDER BY hour
    ''', (date,))
    
    hourly_posture = [dict(row) for row in cursor.fetchall()]
    
    conn.close()
    
    return jsonify({
        'date': date,
        'summary': stats,
        'hourly_blinks': hourly_blinks,
        'hourly_posture': hourly_posture
    })

@app.route('/api/analytics/weekly', methods=['GET'])
def get_weekly_analytics():
    """Get weekly analytics"""
    end_date = datetime.now()
    start_date = end_date - timedelta(days=7)
    
    conn = get_db()
    cursor = conn.cursor()
    
    # Get daily summaries for the week
    cursor.execute('''
        SELECT 
            DATE(start_time) as date,
            COUNT(*) as sessions_count,
            SUM(total_work_time) as total_work_time,
            SUM(total_break_time) as total_break_time,
            AVG(avg_posture_score) as avg_posture_score,
            SUM(eye_strain_alerts) as eye_strain_alerts
        FROM sessions
        WHERE start_time BETWEEN ? AND ?
        GROUP BY DATE(start_time)
        ORDER BY date
    ''', (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')))
    
    daily_stats = [dict(row) for row in cursor.fetchall()]
    
    # Calculate week totals
    cursor.execute('''
        SELECT 
            COUNT(*) as total_sessions,
            SUM(total_work_time) as total_work_time,
            SUM(total_break_time) as total_break_time,
            AVG(avg_posture_score) as avg_posture_score
        FROM sessions
        WHERE start_time BETWEEN ? AND ?
    ''', (start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')))
    
    week_summary = dict(cursor.fetchone())
    
    conn.close()
    
    return jsonify({
        'start_date': start_date.strftime('%Y-%m-%d'),
        'end_date': end_date.strftime('%Y-%m-%d'),
        'daily_stats': daily_stats,
        'week_summary': week_summary
    })

@app.route('/api/analytics/all-sessions', methods=['GET'])
def get_all_sessions():
    """Get all session history"""
    limit = request.args.get('limit', 50, type=int)
    
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT 
            id,
            start_time,
            end_time,
            total_work_time,
            total_break_time,
            total_blinks,
            avg_posture_score,
            eye_strain_alerts
        FROM sessions
        ORDER BY start_time DESC
        LIMIT ?
    ''', (limit,))
    
    sessions = [dict(row) for row in cursor.fetchall()]
    conn.close()
    
    return jsonify({'sessions': sessions})

# ==================== RUN SERVER ====================

if __name__ == '__main__':
    print("🚀 Starting Workstation Health Monitor Backend...")
    print("📊 Database initialized")
    print("🌐 Server running on http://localhost:5000")
    print("\nAPI Endpoints:")
    print("  - POST /api/session/start")
    print("  - POST /api/session/end/<session_id>")
    print("  - POST /api/blink")
    print("  - POST /api/posture")
    print("  - POST /api/break")
    print("  - GET  /api/analytics/daily?date=YYYY-MM-DD")
    print("  - GET  /api/analytics/weekly")
    print("  - GET  /api/analytics/all-sessions")
    print("\n✨ Backend ready for connections!")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
