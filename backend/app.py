# backend/app.py
from flask import Flask
from flask_cors import CORS
from backend.routes import bp
from backend.tle_manager import load_all_tle_data

app = Flask(__name__)

# SECURITY: Restrict CORS to local development ports or specific domains
# Logic: Allow requests from localhost where the frontend is likely running
CORS(app, resources={r"/api/*": {"origins": ["http://localhost:5001", "http://127.0.0.1:5001"]}})

app.register_blueprint(bp)

# Initial TLE load on startup
load_all_tle_data()

if __name__ == "__main__":
    print("Starting Production Server (Waitress) on port 5001...")
    # SECURITY: Use Waitress (Production WSGI) instead of default Flask server
    from waitress import serve
    serve(app, host="0.0.0.0", port=5001)
