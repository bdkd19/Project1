from flask import Flask, render_template, jsonify, redirect, url_for
from apscheduler.schedulers.background import BackgroundScheduler

from threading import Lock, Thread
from datetime import datetime

# Import project modules
from modules.ping_check import scan_networks
from modules.nagios_sync import sync_nagios_hosts
from modules.nagios_check import get_nagios_ips
from modules.zabbix_check import get_zabbix_ips
from modules.verification import compare_results
from modules.alerts import add_alerts

from config import NAGIOS_ENABLED, SCAN_INTERVAL_MINUTES, ZABBIX_ENABLED


# Initialize Flask
app = Flask(__name__)


# Locks
scan_lock = Lock()
data_lock = Lock()


# Store latest scan results in memory
latest_results = {
    "hosts": [],
    "last_scan": None,
    "error": None,
    "scan_status": "Not Started"
}


# Main monitoring scan function
def run_scan():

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

        reachable_ips = scan_networks()

        print(f"Reachable IPs found: {len(reachable_ips)}")


        # STEP 2: Synchronize Nagios configuration using RSYNC

        print("\n[2/5] Synchronizing Nagios Configuration...")

        if NAGIOS_ENABLED:

            sync_nagios_hosts()

        else:

            print("Nagios is disabled in config.py. Skipping.")


        # STEP 3: Read copied Nagios configuration files

        print("\n[3/5] Checking Nagios Inventory...")

        nagios_ips = get_nagios_ips() if NAGIOS_ENABLED else None

        print(f"Nagios IPs found: {len(nagios_ips or [])}")


        # STEP 4: Read Zabbix inventory

        print("\n[4/5] Checking Zabbix Inventory...")

        zabbix_ips = get_zabbix_ips() if ZABBIX_ENABLED else None

        print(f"Zabbix IPs found: {len(zabbix_ips or [])}")


        # STEP 5: Compare all results

        print("\n[5/5] Comparing Monitoring Results...")

        results = compare_results(
            reachable_ips,
            nagios_ips,
            zabbix_ips
        )

        # Mark missing hosts and newly discovered IPs

        results = add_alerts(results)


        # Update dashboard data only after successful completion

        with data_lock:

            latest_results["hosts"] = results

            latest_results["last_scan"] = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            latest_results["error"] = None

            latest_results["scan_status"] = "Completed"


        print("\n====================================")
        print("Monitoring Scan Completed Successfully")
        print("====================================\n")


    except Exception as error:

        print(f"\nMonitoring Scan Failed: {error}")

        with data_lock:

            latest_results["error"] = str(error)

            latest_results["scan_status"] = "Failed"


    finally:

        scan_lock.release()


# Dashboard route
@app.route("/")
def dashboard():

    with data_lock:

        hosts = list(latest_results["hosts"])

        last_scan = latest_results["last_scan"]

        error = latest_results["error"]

        scan_status = latest_results["scan_status"]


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


    # Execute first scan in the background so the dashboard opens immediately
    Thread(target=run_scan, daemon=True).start()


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
