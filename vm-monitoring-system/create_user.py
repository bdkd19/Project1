"""Add a dashboard user or change a password: .venv/bin/python create_user.py"""

from getpass import getpass

from modules.auth import load_users, save_user

MIN_LENGTH = 10


def main():

    username = input("Username: ").strip()

    if not username:
        raise SystemExit("The username cannot be empty.")

    if username in load_users():
        print(f"{username} already exists. This will change the password.")

    password = getpass("Password (hidden while typing): ")

    if len(password) < MIN_LENGTH:
        raise SystemExit(f"Use at least {MIN_LENGTH} characters.")

    if password != getpass("Repeat password: "):
        raise SystemExit("The passwords do not match.")

    save_user(username, password)

    print(f"Saved. You can now log in as {username}.")


if __name__ == "__main__":
    main()
