import threading
import json
import os

TTL_SECONDS = 6 * 60 * 60

_redis_client = None
_redis_url = os.environ.get('REDIS_URL')

if _redis_url:
    try:
        import redis

        _redis_client = redis.from_url(_redis_url, decode_responses=True)
        _redis_client.ping()

        print(f'[progress_store] using Redis at {_redis_url} — safe for multiple gunicorn workers')
    except Exception as e:
        print(f'[progress_store] REDIS_URL set but Redis unreachable ({e}) — '
              f'falling back to in-memory store. This is ONLY safe with a single gunicorn worker.')

        _redis_client = None

else:
    print('[progress_store] REDIS_URL not set — using in-memory store. '
          'This is ONLY safe with a single gunicorn worker (or local dev).')

_local_store = {}
_local_lock = threading.Lock()


def _key(namespace, user_id):
    return f'vitlingo:batch:{namespace}:{user_id}'

def get_progress(namespace, user_id):
    if _redis_client:
        raw = _redis_client.get(_key(namespace, user_id))

        return json.loads(raw) if raw else None

    with _local_lock:
        data = _local_store.get(_key(namespace, user_id))

        return dict(data) if data else None

def set_progress(namespace, user_id, data):
    if _redis_client:
        _redis_client.set(_key(namespace, user_id), json.dumps(data), ex=TTL_SECONDS)

        return dict(data)

    with _local_lock:
        _local_store[_key(namespace, user_id)] = dict(data)

        return dict(data)

def update_progress(namespace, user_id, **fields):
    key = _key(namespace, user_id)

    if _redis_client:
        raw = _redis_client.get(key)
        data = json.loads(raw) if raw else {}
        data.update(fields)
        _redis_client.set(key, json.dumps(data), ex=TTL_SECONDS)

        return data

    with _local_lock:
        data = _local_store.get(key, {})
        data.update(fields)
        _local_store[key] = data

        return dict(data)

def clear_progress(namespace, user_id):
    key = _key(namespace, user_id)

    if _redis_client:
        _redis_client.delete(key)

        return

    with _local_lock:
        _local_store.pop(key, None)
