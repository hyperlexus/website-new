# main.py
from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import json
import os

# --- NEW: Import database and blueprint ---
from fw_db.models import db
from routes.fzk import fzk_bp

from dotenv import load_dotenv
load_dotenv()

app = Flask(__name__)
CORS(app)

# --- NEW: Database Configuration ---
# Creates a file 'fzk_database.db' in the same directory as main.py
base_dir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(base_dir, 'fzk_database.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# Initialize the DB with the Flask app
db.init_app(app)
# Register the blueprint routes
app.register_blueprint(fzk_bp)

def load_bot_data():
    db_path = "/home/hyperlexus/blueshellbot2/database.json"
    if not os.path.exists(db_path):
        return None
    with open(db_path, 'r') as f:
        return json.load(f)

@app.route('/api/pinfo', methods=['POST'])
def get_pinfo():
    data = request.get_json(force=True, silent=True)
    if not data or 'pid' not in data:
        return jsonify({"error": "No PID provided"}), 400

    pid = data.get('pid')
    url = "http://rwfc.net/api/pinfo"

    try:
        headers = {'Content-Type': 'application/json'}
        response = requests.post(url, json={"pid": pid}, headers=headers, timeout=10)

        if response.status_code != 200:
            return jsonify({
                "error": f"Upstream API returned {response.status_code}",
                "content": response.text[:100]
            }), response.status_code

        return jsonify(response.json())

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/bot/commands', methods=['GET'])
def get_bot_commands():
    data = load_bot_data()
    if data is None:
        return jsonify({"error": "Database not found"}), 404
    
    commands = data.get("p_commands", [])
    return jsonify(commands)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=3008)