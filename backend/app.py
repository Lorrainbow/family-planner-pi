import json
import os
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import requests
from flask import Flask, jsonify, redirect, render_template, request
from flask_cors import CORS

try:
    from zigbee_handler import ZigbeeHandler
except ImportError:  # pragma: no cover - allows tests to import module without hardware deps
    ZigbeeHandler = None

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR.parent / 'config' / 'settings.json'
TASKS_PATH = BASE_DIR / 'tasks.json'
CALENDAR_TOKENS_PATH = BASE_DIR / 'calendar_tokens.json'


def load_settings():
    if CONFIG_PATH.exists():
        with CONFIG_PATH.open('r', encoding='utf-8') as config_file:
            return json.load(config_file)
    return {}


settings = load_settings()
mqtt_settings = settings.get('mqtt', {})
web_settings = settings.get('web', {})
google_settings = settings.get('google', {})
HOST = web_settings.get('host', '0.0.0.0')
PORT = web_settings.get('port', 5000)

# Optional allow-list of names the camera is allowed to log in as. If you add
# a "people": ["Lorraine", "..."] entry to config/settings.json, only those
# names will be accepted -- anything else is rejected. If you don't add one,
# any non-empty name is accepted.
KNOWN_PEOPLE = settings.get('people', [])

# Shared secret the camera script must send, on top of the localhost check
# below. Optional but recommended if the Pi is ever reachable beyond
# localhost. Set the same value in the CAMERA_LOGIN_TOKEN env var on both
# this app and the camera bridge script.
CAMERA_LOGIN_TOKEN = os.environ.get('CAMERA_LOGIN_TOKEN', '')

app = Flask(__name__, static_folder='../frontend', template_folder='../frontend', static_url_path='')
CORS(app)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'dev-secret-key')

tasks_lock = threading.Lock()

# --- current logged-in family member (shared kiosk-style login, driven by
# the camera's face recognition rather than a browser login form) ---
session_lock = threading.Lock()
current_session = {'name': None, 'loggedInAt': None}

GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID') or google_settings.get('client_id', '')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET') or google_settings.get('client_secret', '')
GOOGLE_REDIRECT_URI = os.environ.get('GOOGLE_REDIRECT_URI') or google_settings.get('redirect_uri', 'http://localhost:5000/calendar/callback')
GOOGLE_SCOPES = 'https://www.googleapis.com/auth/calendar.readonly'


def load_tasks():
    if not TASKS_PATH.exists():
        return []
    try:
        with TASKS_PATH.open('r', encoding='utf-8') as tasks_file:
            return json.load(tasks_file)
    except (json.JSONDecodeError, OSError):
        return []


def save_tasks(tasks):
    with TASKS_PATH.open('w', encoding='utf-8') as tasks_file:
        json.dump(tasks, tasks_file, indent=2)


def load_calendar_tokens():
    if not CALENDAR_TOKENS_PATH.exists():
        return {}
    try:
        with CALENDAR_TOKENS_PATH.open('r', encoding='utf-8') as tokens_file:
            return json.load(tokens_file)
    except (json.JSONDecodeError, OSError):
        return {}


def save_calendar_tokens(tokens):
    with CALENDAR_TOKENS_PATH.open('w', encoding='utf-8') as tokens_file:
        json.dump(tokens, tokens_file, indent=2)


def get_google_auth_url():
    params = {
        'client_id': GOOGLE_CLIENT_ID,
        'redirect_uri': GOOGLE_REDIRECT_URI,
        'response_type': 'code',
        'scope': GOOGLE_SCOPES,
        'access_type': 'offline',
        'prompt': 'consent'
    }
    return 'https://accounts.google.com/o/oauth2/v2/auth?' + urlencode(params)


def exchange_code_for_tokens(code):
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise RuntimeError('Google OAuth credentials are not configured')
    payload = {
        'code': code,
        'client_id': GOOGLE_CLIENT_ID,
        'client_secret': GOOGLE_CLIENT_SECRET,
        'redirect_uri': GOOGLE_REDIRECT_URI,
        'grant_type': 'authorization_code'
    }
    response = requests.post('https://oauth2.googleapis.com/token', data=payload, timeout=20)
    response.raise_for_status()
    return response.json()


def refresh_google_tokens(refresh_token):
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise RuntimeError('Google OAuth credentials are not configured')
    payload = {
        'client_id': GOOGLE_CLIENT_ID,
        'client_secret': GOOGLE_CLIENT_SECRET,
        'refresh_token': refresh_token,
        'grant_type': 'refresh_token'
    }
    response = requests.post('https://oauth2.googleapis.com/token', data=payload, timeout=20)
    response.raise_for_status()
    return response.json()


def get_valid_google_access_token(tokens):
    if not tokens:
        return None

    access_token = tokens.get('access_token')
    expires_at = tokens.get('expires_at')
    if access_token and (expires_at is None or expires_at > int(datetime.now().timestamp())):
        return access_token

    refresh_token = tokens.get('refresh_token')
    if refresh_token:
        try:
            refreshed_tokens = refresh_google_tokens(refresh_token)
        except Exception:
            return None
        if refreshed_tokens.get('access_token'):
            updated_tokens = dict(tokens)
            updated_tokens.update(refreshed_tokens)
            if refreshed_tokens.get('expires_in'):
                updated_tokens['expires_at'] = int(datetime.now().timestamp()) + int(refreshed_tokens['expires_in'])
            save_calendar_tokens(updated_tokens)
            return refreshed_tokens['access_token']

    return None


def parse_event_datetime(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str):
        normalized = value.replace('Z', '+00:00')
        try:
            return datetime.fromisoformat(normalized)
        except ValueError:
            try:
                return datetime.fromisoformat(value)
            except ValueError:
                return None
    return None


def is_event_on_date(event, target_date):
    start = event.get('start')
    if isinstance(start, dict):
        start_value = start.get('dateTime') or start.get('date')
    else:
        start_value = start
    if not start_value:
        return False

    start_dt = parse_event_datetime(start_value)
    if start_dt is None:
        return False

    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=timezone.utc)

    return start_dt.astimezone(timezone.utc).date() == target_date


def filter_events_for_today(events):
    today = datetime.now().date()
    return filter_events_for_range(events, today, today)


def filter_events_for_range(events, start_date, end_date):
    start_dt = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc)
    filtered = []
    for event in events:
        event_start = event.get('start')
        if isinstance(event_start, dict):
            start_value = event_start.get('dateTime') or event_start.get('date')
        else:
            start_value = event_start
        if not start_value:
            continue
        start = parse_event_datetime(start_value)
        if start is None:
            continue
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        if start_dt <= start <= end_dt:
            filtered.append(event)
    return filtered


def build_google_calendar_url(range_name='today'):
    today = datetime.now().date()
    if range_name == 'tomorrow':
        start_date = today + timedelta(days=1)
        end_date = start_date
    elif range_name == 'week':
        start_date = today
        end_date = today + timedelta(days=6)
    else:
        start_date = today
        end_date = today

    start_dt = datetime.combine(start_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, datetime.max.time()).replace(tzinfo=timezone.utc)
    params = {
        'maxResults': 50,
        'singleEvents': 'true',
        'timeMin': start_dt.isoformat().replace('+00:00', 'Z'),
        'timeMax': end_dt.isoformat().replace('+00:00', 'Z')
    }
    return 'https://www.googleapis.com/calendar/v3/calendars/primary/events?' + urlencode(params)


def fetch_google_events(access_token, range_name='today'):
    headers = {'Authorization': f'Bearer {access_token}'}
    url = build_google_calendar_url(range_name)
    response = requests.get(url, headers=headers, timeout=20)
    response.raise_for_status()
    data = response.json()
    items = data.get('items', [])
    transformed = [
        {
            'id': item.get('id'),
            'summary': item.get('summary', 'Untitled event'),
            'start': item.get('start', {}).get('dateTime') or item.get('start', {}).get('date'),
            'end': item.get('end', {}).get('dateTime') or item.get('end', {}).get('date'),
            'location': item.get('location', ''),
            'description': item.get('description', '')
        }
        for item in items
    ]

    today = datetime.now().date()
    if range_name == 'tomorrow':
        start_date = today + timedelta(days=1)
        end_date = start_date
    elif range_name == 'week':
        start_date = today
        end_date = today + timedelta(days=6)
    else:
        start_date = today
        end_date = today

    return filter_events_for_range(transformed, start_date, end_date)


def create_task(description, assigned_to, created_by=None):
    task = {
        'id': f"{int(datetime.utcnow().timestamp() * 1000)}_{os.urandom(4).hex()}",
        'description': description,
        'assignedTo': assigned_to,
        'createdBy': created_by or 'system',
        'createdAt': datetime.utcnow().isoformat() + 'Z',
        'completed': False,
        'completedAt': None
    }
    with tasks_lock:
        tasks = load_tasks()
        tasks.append(task)
        save_tasks(tasks)
    return task


def update_task(task_id, patch):
    with tasks_lock:
        tasks = load_tasks()
        for task in tasks:
            if task.get('id') == task_id:
                task.update(patch)
                save_tasks(tasks)
                return task
    return None


def create_task_from_button(device_name, payload):
    if not isinstance(payload, dict):
        return None
    button_mappings = mqtt_settings.get('button_mappings', {})
    device_config = button_mappings.get(device_name, {})
    action = payload.get('action') or payload.get('click') or payload.get('state')
    if not action:
        print(f"No action field found in payload for {device_name}")
        return None

    mapping = device_config.get(str(action))
    if not mapping:
        print(f"No mapping configured for device '{device_name}' action '{action}'")
        return None

    description = mapping.get('description')
    assigned_to = mapping.get('assignedTo')
    if not description or not assigned_to:
        print(f"Invalid task mapping for '{device_name}' action '{action}'")
        return None

    task = create_task(description, assigned_to, created_by=f'button:{device_name}')
    print(f"Created task from Zigbee button: {task}")
    return task


def is_local_request():
    """True if the request came from this same machine (loopback)."""
    return request.remote_addr in ('127.0.0.1', '::1', 'localhost')


@app.route('/')
def index():
    return render_template('users.html')


@app.route('/api/tasks', methods=['GET'])
def api_get_tasks():
    with tasks_lock:
        tasks = load_tasks()
    return jsonify(tasks)


@app.route('/api/calendar/auth-url')
def api_calendar_auth_url():
    return jsonify({'authUrl': get_google_auth_url()})


@app.route('/calendar/callback')
def calendar_callback():
    code = request.args.get('code')
    error = request.args.get('error')
    if error:
        return jsonify({'error': error}), 400
    if not code:
        return jsonify({'error': 'No authorization code provided'}), 400

    try:
        tokens = exchange_code_for_tokens(code)
    except Exception as exc:
        return jsonify({'error': str(exc)}), 500

    save_calendar_tokens(tokens)
    return redirect('/calendar.html')


@app.route('/api/calendar/events')
def api_calendar_events():
    range_name = request.args.get('range', 'today').lower()
    tokens = load_calendar_tokens()
    access_token = get_valid_google_access_token(tokens)
    if not access_token:
        return jsonify({'connected': False, 'events': []})

    try:
        events = fetch_google_events(access_token, range_name)
    except Exception as exc:
        return jsonify({'connected': False, 'events': [], 'error': str(exc)})

    return jsonify({'connected': True, 'events': events, 'range': range_name})


@app.route('/api/tasks', methods=['POST'])
def api_add_task():
    data = request.get_json(silent=True) or {}
    description = data.get('description')
    assigned_to = data.get('assignedTo')
    created_by = data.get('createdBy', 'web')
    if not description or not assigned_to:
        return jsonify({'error': 'description and assignedTo are required'}), 400
    task = create_task(description, assigned_to, created_by=created_by)
    return jsonify(task), 201


@app.route('/api/tasks/<task_id>', methods=['PUT'])
def api_update_task(task_id):
    patch = request.get_json(silent=True) or {}
    allowed_fields = {'description', 'assignedTo', 'completed', 'completedAt'}
    patch = {k: v for k, v in patch.items() if k in allowed_fields}
    if not patch:
        return jsonify({'error': 'No valid fields in request'}), 400
    task = update_task(task_id, patch)
    if task is None:
        return jsonify({'error': 'Task not found'}), 404
    return jsonify(task)


@app.route('/api/login', methods=['POST'])
def api_login():
    """Called by the camera bridge script when it recognises someone.
    Restricted to localhost (plus an optional shared token) since there's
    no password here -- the camera's face match IS the credential."""
    if not is_local_request():
        return jsonify({'error': 'forbidden'}), 403

    if CAMERA_LOGIN_TOKEN:
        provided_token = request.headers.get('X-Camera-Token', '')
        if provided_token != CAMERA_LOGIN_TOKEN:
            return jsonify({'error': 'invalid token'}), 403

    data = request.get_json(silent=True) or {}
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'name is required'}), 400
    if KNOWN_PEOPLE and name not in KNOWN_PEOPLE:
        return jsonify({'error': f"'{name}' is not a recognised household member"}), 400

    with session_lock:
        current_session['name'] = name
        current_session['loggedInAt'] = datetime.utcnow().isoformat() + 'Z'
        session_snapshot = dict(current_session)

    print(f"Logged in via camera: {name}")
    return jsonify(session_snapshot)


@app.route('/api/logout', methods=['POST'])
def api_logout():
    """Called by the 'Log out' button in the frontend."""
    with session_lock:
        current_session['name'] = None
        current_session['loggedInAt'] = None

    return jsonify({'name': None, 'loggedInAt': None})


@app.route('/api/session/current', methods=['GET'])
def api_current_session():
    """Polled by the frontend to find out who (if anyone) is logged in."""
    with session_lock:
        return jsonify(dict(current_session))


def start_zigbee_mqtt():
    if not mqtt_settings or ZigbeeHandler is None:
        print('MQTT settings not found in config/settings.json or Zigbee support is unavailable; Zigbee MQTT will not start.')
        return
    zigbee_handler = ZigbeeHandler(mqtt_settings, create_task_from_button)
    zigbee_handler.start()


if __name__ == '__main__':
    start_zigbee_mqtt()
    app.run(host=HOST, port=PORT, debug=True, use_reloader=False)
