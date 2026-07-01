import os
from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from db.connection import init_db
from routes.auth import auth_bp
from routes.tracks import tracks_bp
from routes.lyrics import lyrics_bp
from routes.train import train_bp
from routes.stats import stats_bp
from routes.vocab import vocab_bp

app = Flask(__name__)
CORS(app, origins=os.environ.get('CORS_ORIGINS', 'http://localhost:3000'))

app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET', 'change-me-in-production')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = 60 * 60 * 24 * 7
app.config['JWT_DECODE_LEEWAY'] = 120

JWTManager(app)

init_db()

app.register_blueprint(auth_bp, url_prefix='/api/auth')
app.register_blueprint(tracks_bp, url_prefix='/api/tracks')
app.register_blueprint(lyrics_bp, url_prefix='/api/lyrics')
app.register_blueprint(train_bp, url_prefix='/api/train')
app.register_blueprint(stats_bp, url_prefix='/api/stats')
app.register_blueprint(vocab_bp, url_prefix='/api/vocab')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=os.environ.get('FLASK_DEBUG', 'false') == 'true')
