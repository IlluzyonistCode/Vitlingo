from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from db.connection import get_db
from extensions import limiter

auth_bp = Blueprint('auth', __name__)


@auth_bp.post('/register')
@limiter.limit('5 per hour')
def register():
    data = request.json
    email = (data.get('email') or '').strip().lower()
    password = data.get('password', '')

    if not email or not password:
        return jsonify(error='Email and password required'), 400

    if len(password) < 8:
        return jsonify(error='Password must be at least 8 characters'), 400

    hashed = generate_password_hash(password)

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('SELECT id FROM users WHERE email = %s', (email,))

        if cur.fetchone():
            return jsonify(error='Email already registered'), 409

        cur.execute(
            'INSERT INTO users (email, password) VALUES (%s, %s)',
            (email, hashed)
        )

        user_id = cur.lastrowid

    token = create_access_token(identity=str(user_id))

    return jsonify(token=token, email=email), 201

@auth_bp.post('/login')
@limiter.limit('10 per minute')
def login():
    data = request.json
    email = (data.get('email') or '').strip().lower()
    password = data.get('password', '')

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('SELECT id, password FROM users WHERE email = %s', (email,))
        user = cur.fetchone()

    if not user or not check_password_hash(user['password'], password):
        return jsonify(error='Invalid credentials'), 401

    token = create_access_token(identity=str(user['id']))

    return jsonify(token=token, email=email)

@auth_bp.get('/me')
@jwt_required()
def me():
    user_id = int(get_jwt_identity())

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('SELECT id, email, created_at FROM users WHERE id = %s', (user_id,))
        user = cur.fetchone()

    if not user:
        return jsonify(error='User not found'), 404

    return jsonify(user)

@auth_bp.put('/password')
@jwt_required()
@limiter.limit('5 per hour')
def change_password():
    user_id = int(get_jwt_identity())

    data = request.json
    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '')

    if not current_password or not new_password:
        return jsonify(error='Current and new password required'), 400

    if len(new_password) < 8:
        return jsonify(error='New password must be at least 8 characters'), 400

    if new_password == current_password:
        return jsonify(error='New password must differ from current password'), 400

    with get_db() as conn:
        cur = conn.cursor()
        cur.execute('SELECT password FROM users WHERE id = %s', (user_id,))
        user = cur.fetchone()

        if not user or not check_password_hash(user['password'], current_password):
            return jsonify(error='Current password is incorrect'), 401

        hashed = generate_password_hash(new_password)
        cur.execute('UPDATE users SET password = %s WHERE id = %s', (hashed, user_id))

    return jsonify(message='Password updated')
