import json
import os

from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

# Holds {username: password hash}. Passwords themselves are never saved.
USERS_FILE = Path(__file__).resolve().parent.parent / "users.json"

# SHA-512 with a random salt, repeated many times to slow down guessing
HASH_METHOD = "pbkdf2:sha512:210000"

# Checked when the username is wrong, so both cases take equally long
DUMMY_HASH = generate_password_hash("unused", method=HASH_METHOD)


def load_users():

    if not USERS_FILE.exists():
        return {}

    return json.loads(USERS_FILE.read_text())


def save_user(username, password):
    """Add a user, or change the password of an existing one."""

    users = load_users()
    users[username] = generate_password_hash(password, method=HASH_METHOD)

    # Readable only by the current Ubuntu user
    temporary = USERS_FILE.with_suffix(".tmp")
    temporary.touch(mode=0o600)
    temporary.write_text(json.dumps(users, indent=2))
    os.replace(temporary, USERS_FILE)


def check_login(username, password):

    saved_hash = load_users().get(username)
    correct = check_password_hash(saved_hash or DUMMY_HASH, password)

    return saved_hash is not None and correct
