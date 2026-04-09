import sqlite3
import time
import os
import math
from flask import Blueprint, request, jsonify
from dotenv import load_dotenv

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.abspath(os.path.join(CURRENT_DIR, '..'))
ENV_PATH = os.path.join(BASE_DIR, '.env')
load_dotenv(ENV_PATH)
ADMIN_SECRET = os.getenv("ADMIN_SECRET", "fallback_default_secret")
confessions_bp = Blueprint('confessions', __name__)
DB_PATH = 'confessions.db'

RATE_LIMIT_STORE = {}
RATE_LIMIT_SECONDS = 300

def get_client_addr():
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    return request.remote_addr

def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS confessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                upvotes INTEGER DEFAULT 0,
                downvotes INTEGER DEFAULT 0,
                submitter_ip TEXT, 
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS votes (
                confession_id INTEGER,
                ip_address TEXT,
                vote_type TEXT,
                PRIMARY KEY (confession_id, ip_address),
                FOREIGN KEY (confession_id) REFERENCES confessions (id)
            )
        ''')
        conn.commit()

init_db()

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

@confessions_bp.route('/api/confessions', methods=['GET'])
def get_confessions():
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 25, type=int)
    offset = (page - 1) * limit

    conn = get_db_connection()
    total_count = conn.execute('SELECT COUNT(*) FROM confessions').fetchone()[0]
    
    confessions = conn.execute(
        'SELECT id, text, upvotes, downvotes, created_at FROM confessions ORDER BY created_at DESC LIMIT ? OFFSET ?',
        (limit, offset)
    ).fetchall()
    conn.close()
    
    total_pages = math.ceil(total_count / limit) if total_count > 0 else 1

    return jsonify({
        "confessions": [dict(row) for row in confessions],
        "current_page": page,
        "total_pages": total_pages
    })

@confessions_bp.route('/api/confessions', methods=['POST'])
def submit_confession():
    client_addr = get_client_addr()
    current_time = time.time()
    
    if client_addr in RATE_LIMIT_STORE:
        time_since_last = current_time - RATE_LIMIT_STORE[client_addr]
        if time_since_last < RATE_LIMIT_SECONDS:
            return jsonify({"error": f"slow down! let other people make confessions too."}), 429
            
    data = request.get_json(force=True, silent=True)
    if not data or 'text' not in data:
        return jsonify({"error": "No text provided"}), 400
        
    text = data.get('text', '').strip()
    
    if not text:
        return jsonify({"error": "Confession cannot be empty."}), 400
    if len(text) > 500:
        return jsonify({"error": "Confession is too long (max 500 characters)."}), 400
        
    conn = get_db_connection()
    conn.execute('INSERT INTO confessions (text, submitter_ip) VALUES (?, ?)', (text, client_addr))
    conn.commit()
    conn.close()
    
    RATE_LIMIT_STORE[client_addr] = current_time
    
    return jsonify({"success": True}), 201

@confessions_bp.route('/api/confessions/<int:confession_id>/vote', methods=['POST'])
def vote_confession(confession_id):
    client_addr = get_client_addr()
    data = request.get_json(force=True, silent=True)
    
    if not data or 'type' not in data:
        return jsonify({"error": "Vote type not provided"}), 400
        
    vote_type = data.get('type')
    if vote_type not in ['up', 'down']:
        return jsonify({"error": "Invalid vote type"}), 400
        
    conn = get_db_connection()
    confession = conn.execute('SELECT * FROM confessions WHERE id = ?', (confession_id,)).fetchone()
    if not confession:
        conn.close()
        return jsonify({"error": "Confession not found"}), 404
        
    existing_vote = conn.execute('SELECT * FROM votes WHERE confession_id = ? AND ip_address = ?', (confession_id, client_addr)).fetchone()
    if existing_vote:
        conn.close()
        return jsonify({"error": "You already voted on this confession!"}), 403
        
    conn.execute('INSERT INTO votes (confession_id, ip_address, vote_type) VALUES (?, ?, ?)', (confession_id, client_addr, vote_type))
    
    if vote_type == 'up':
        conn.execute('UPDATE confessions SET upvotes = upvotes + 1 WHERE id = ?', (confession_id,))
    else:
        conn.execute('UPDATE confessions SET downvotes = downvotes + 1 WHERE id = ?', (confession_id,))
        
    conn.commit()
    
    updated = conn.execute('SELECT upvotes, downvotes FROM confessions WHERE id = ?', (confession_id,)).fetchone()
    conn.close()
    
    return jsonify(dict(updated))

@confessions_bp.route('/api/admin/snoop', methods=['GET'])
def admin_snoop():
    secret_key = request.args.get('secret')
    page = request.args.get('page', 1, type=int)
    limit = request.args.get('limit', 25, type=int)
    offset = (page - 1) * limit
    
    if secret_key != ADMIN_SECRET: 
        return jsonify({"error": "Unauthorized"}), 401
        
    conn = get_db_connection()
    total_count = conn.execute('SELECT COUNT(*) FROM confessions').fetchone()[0]
    all_data = conn.execute(
        'SELECT id, text, upvotes, downvotes, submitter_ip, created_at FROM confessions ORDER BY created_at DESC LIMIT ? OFFSET ?',
        (limit, offset)
    ).fetchall()
    conn.close()
    
    total_pages = math.ceil(total_count / limit) if total_count > 0 else 1
    
    return jsonify({
        "confessions": [dict(row) for row in all_data],
        "current_page": page,
        "total_pages": total_pages
    })

@confessions_bp.route('/api/admin/confessions/<int:confession_id>', methods=['DELETE'])
def delete_confession(confession_id):
    secret_key = request.args.get('secret').strip()
    
    if secret_key != ADMIN_SECRET: 
        return jsonify({"error": "Unauthorized"}), 401
        
    conn = get_db_connection()
    
    conn.execute('DELETE FROM votes WHERE confession_id = ?', (confession_id,))
    cursor = conn.execute('DELETE FROM confessions WHERE id = ?', (confession_id,))
    conn.commit()
    
    if cursor.rowcount == 0:
        conn.close()
        return jsonify({"error": "Confession not found"}), 404
        
    conn.close()
    return jsonify({"success": True})