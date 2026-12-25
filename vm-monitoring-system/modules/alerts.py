import json
import os

from datetime import datetime
from pathlib import Path

# Remembers when each IP first answered ping, so new VMs can be recognised.
# Delete this file to start again with a fresh baseline.
SEEN_FILE = Path(__file__).resolve().parent.parent / "data" / "seen_ips.json"


def load_seen():
    """Return {ip: first seen time}, or None if no baseline exists yet."""

    if not SEEN_FILE.exists():
        return None

    return json.loads(SEEN_FILE.read_text())


def save_seen(seen):
    SEEN_FILE.parent.mkdir(exist_ok=True)

    # Write to a second file first so a crash cannot damage the real one
    temporary = SEEN_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(seen, indent=2))
    os.replace(temporary, SEEN_FILE)


def add_alerts(results, save=True):
    """Add "missing", "reason" and "new_since" to every host.

    save=False: do not remember the IPs of this scan.
    """

    seen = load_seen()
    first_run = seen is None
    seen = seen or {}
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    changed = False

    for host in results:

        # IPs in the first scan are the baseline (None), later ones are new
        if host["reachable"] and host["ip"] not in seen:
            seen[host["ip"]] = None if first_run else now
            changed = True

        # A disabled source is None, so only a real False counts as missing
        host["missing"] = [
            name for name, key in (("Nagios", "nagios"), ("Zabbix", "zabbix"))
            if host[key] is False
        ]

        reasons = []

        if not host["reachable"]:
            reasons.append("No ping reply")

        if host["missing"]:
            reasons.append("Not present in " + " or ".join(host["missing"]))

        host["reason"] = "; ".join(reasons)

        # Stays an alert until the IP is added to monitoring
        host["new_since"] = (
            seen.get(host["ip"])
            if host["reachable"] and host["missing"] else None
        )

    if changed and save:
        save_seen(seen)

    return results
