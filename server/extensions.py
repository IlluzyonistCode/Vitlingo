import os
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO

limiter = Limiter(
    get_remote_address,
    default_limits=[],
    storage_uri='memory://'
)

REDIS_URL = os.environ.get('REDIS_URL')

socketio = SocketIO(
    cors_allowed_origins=os.environ.get('CORS_ORIGINS', 'http://localhost:3000'),
    async_mode='threading',
    message_queue=REDIS_URL
)
