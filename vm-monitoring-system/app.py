from flask import (
    Flask, jsonify, redirect, render_template, request, session, url_for
)
from apscheduler.schedulers.background import BackgroundScheduler

import secrets
import time

from threading import Lock, Thread
from datetime import datetime

# Import project modules
from modules.ping_check import scan_networks
from modules.nagios_sync import sync_nagios_hosts
from modules.nagios_check import get_nagios_ips
from modules.zabbix_check import get_zabbix_ips
from modules.verification import compare_results
from modules.alerts import add_alerts
from modules.auth import check_login, load_users

from config import NAGIOS_ENABLED, SCAN_INTERVAL_MINUTES, ZABBIX_ENABLED


# Initialize Flask
app = Flask(__name__)

# A new key at every start, so restarting the app logs everyone out
app.secret_key = secrets.token_hex(32)

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# Ask for the password again after this many hours
LOGIN_HOURS = 8


# Locks
scan_lock = Lock()
data_lock = Lock()


# Store latest scan results in memory
latest_results = {
    "hosts": [],
    "last_scan": None,
    "error": None,
    "warnings": [],
    "unknown": [],
    "quick": False,
    "scan_status": "Not Started"
}


# Last list read successfully: {name: (ips, time)}
last_good = {}


def fetch_nagios_ips():

    sync_nagios_hosts()

    return get_nagios_ips()


def read_source(name, enabled, fetch):
    """Return (ips, warning). A failing source must not stop the scan."""

    if not enabled:

        print(f"{name} is disabled in config.py. Skipping.")

        return None, None

    try:

        ips = fetch()

    except Exception as error:

        print(f"{name} failed: {error}")

        if name in last_good:

            ips, saved_at = last_good[name]

            return ips, f"{name} failed. Using its list from {saved_at}. {error}"

        return None, f"{name} failed and has no earlier list to use. {error}"

    last_good[name] = (ips, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    print(f"{name} IPs found: {len(ips)}")

    return ips, None


# Main monitoring scan function
# quick: ping only once, to show the first results sooner
def run_scan(quick=False):

    # Prevent multiple scans from running simultaneously
    if not scan_lock.acquire(blocking=False):

        print("A scan is already running. Skipping this request.")

        return

    try:

        with data_lock:

            latest_results["scan_status"] = "Running"

        print("\n====================================")
        print("Starting VM Monitoring Scan")
        print("====================================")

        # STEP 1: Ping scan all configured VLAN networks

        print("\n[1/5] Starting Ping Scan...")

        reachable_ips = scan_networks(ping_count=1 if quick else 2)

        print(f"Reachable IPs found: {len(reachable_ips)}")


        # No reply at all usually means this computer is offline. Stop here,
        # otherwise every monitored VM would wrongly show as Critical.
        if not reachable_ips:

            raise RuntimeError(
                "No IP answered ping. Check the VPN or network connection."
            )


        # STEP 2 and 3: Copy the Nagios files, then read them

        print("\n[2/5] Synchronizing Nagios Configuration...")
        print("[3/5] Checking Nagios Inventory...")

        nagios_ips, nagios_warning = read_source(
            "Nagios", NAGIOS_ENABLED, fetch_nagios_ips
        )


        # STEP 4: Read Zabbix inventory

        print("\n[4/5] Checking Zabbix Inventory...")

        zabbix_ips, zabbix_warning = read_source(
            "Zabbix", ZABBIX_ENABLED, get_zabbix_ips
        )

        warnings = [w for w in (nagios_warning, zabbix_warning) if w]

        # Sources that are turned on but have no list at all
        unknown = [
            name for name, enabled, ips in (
                ("Nagios", NAGIOS_ENABLED, nagios_ips),
                ("Zabbix", ZABBIX_ENABLED, zabbix_ips)
            )
            if enabled and ips is None
        ]


        # STEP 5: Compare all results

        print("\n[5/5] Comparing Monitoring Results...")

        results = compare_results(
            reachable_ips,
            nagios_ips,
            zabbix_ips,
            incomplete=bool(unknown)
        )

        # Mark missing hosts and newly discovered IPs

        # A quick scan can miss an IP, so it must not decide which IPs are new

        results = add_alerts(results, save=not quick)


        # Update dashboard data only after successful completion

        with data_lock:

            latest_results["hosts"] = results

            latest_results["last_scan"] = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            latest_results["error"] = None

            latest_results["warnings"] = warnings

            latest_results["unknown"] = unknown

            latest_results["quick"] = quick

            latest_results["scan_status"] = (
                "Completed with warnings" if warnings else "Completed"
            )


        print("\n====================================")
        print("Monitoring Scan Completed" + (" With Warnings" if warnings else " Successfully"))
        print("====================================\n")


    except Exception as error:

        print(f"\nMonitoring Scan Failed: {error}")

        with data_lock:

            latest_results["error"] = str(error)

            latest_results["scan_status"] = "Failed"


    finally:

        scan_lock.release()


# After starting: show quick results first, then check again with two pings
def run_first_scans():

    run_scan(quick=True)

    run_scan()


# Runs before every page: without a valid login only the login page opens
@app.before_request
def require_login():

    if request.endpoint in ("login", "static"):

        return None

    logged_in = (
        session.get("user") in load_users()
        and time.time() - session.get("login_at", 0) < LOGIN_HOURS * 3600
    )

    if logged_in:

        return None

    session.clear()

    if request.path.startswith("/api/"):

        return jsonify({"error": "Login required"}), 401

    return redirect(url_for("login"))


# Stop the browser from keeping private pages after logout
@app.after_request
def disable_page_cache(response):

    if request.endpoint != "static":

        response.headers["Cache-Control"] = "no-store"

    return response


# Login page
@app.route("/login", methods=["GET", "POST"])
def login():

    error = None
    username = ""

    if request.method == "POST":

        username = request.form.get("username", "").strip()

        if check_login(username, request.form.get("password", "")):

            session.clear()
            session["user"] = username
            session["login_at"] = time.time()

            return redirect(url_for("dashboard"))

        error = "Wrong username or password."

    return render_template(
        "login.html",
        error=error,
        username=username,
        has_users=bool(load_users())
    ), 401 if error else 200


@app.route("/logout", methods=["POST"])
def logout():

    session.clear()

    return redirect(url_for("login"))


# Dashboard route
@app.route("/")
def dashboard():

    with data_lock:

        hosts = list(latest_results["hosts"])

        last_scan = latest_results["last_scan"]

        error = latest_results["error"]

        scan_status = latest_results["scan_status"]

        warnings = latest_results["warnings"]

        unknown = latest_results["unknown"]

        quick = latest_results["quick"]


    # Calculate dashboard summary
    summary = {

        "total": len(hosts),

        "healthy": sum(
            host["status"] == "Healthy"
            for host in hosts
        ),

        "warning": sum(
            host["status"] == "Warning"
            for host in hosts
        ),

        "critical": sum(
            host["status"] == "Critical"
            for host in hosts
        )

    }


    return render_template(

        "dashboard.html",

        hosts=hosts,

        summary=summary,

        last_scan=last_scan,

        error=error,

        warnings=warnings,

        unknown=unknown,

        quick=quick,

        scan_status=scan_status

    )


# Manual scan route
@app.route("/scan", methods=["POST"])
def manual_scan():

    Thread(target=run_scan, daemon=True).start()

    return redirect(url_for("dashboard"))


# API endpoint to get monitoring results
@app.route("/api/results")
def api_results():

    with data_lock:

        return jsonify(latest_results)


# Application entry point
if __name__ == "__main__":

    # Initialize scheduler
    scheduler = BackgroundScheduler()


    # Schedule automatic scan every configured interval
    scheduler.add_job(

        run_scan,

        trigger="interval",

        minutes=SCAN_INTERVAL_MINUTES,

        max_instances=1

    )


    # Start scheduler
    scheduler.start()


    # Execute first scans in the background so the dashboard opens immediately
    Thread(target=run_first_scans, daemon=True).start()


    try:

        print("VM Monitoring Dashboard Starting...")

        app.run(

            host="127.0.0.1",

            port=5000,

            debug=False,

            use_reloader=False

        )


    finally:

        scheduler.shutdown()
