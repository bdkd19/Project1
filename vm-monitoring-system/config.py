import os
from pathlib import Path


# =====================================
# NETWORK CONFIGURATION
# =====================================

NETWORKS = [
    "172.29.103.0/24",
    "172.29.104.0/24",
    "172.29.129.0/24",
    "172.29.130.0/24",
    "172.29.131.0/24",
    "172.29.132.0/24",
    "172.29.133.0/24",
    "172.29.134.0/24",
    "172.29.135.0/24",
    "172.29.217.0/24",
    "172.29.218.0/24",
    "172.29.220.0/24",
    "172.29.221.0/24",
    "172.29.222.0/24",
    "172.29.32.0/24",
    "172.29.78.0/24",
    "172.30.122.0/24",
    "172.30.124.0/24",
    "172.30.125.0/24",
    "172.30.214.0/24"
]


# =====================================
# SCAN CONFIGURATION
# =====================================

SCAN_INTERVAL_MINUTES = 5

PING_TIMEOUT = 1

MAX_WORKERS = 100


# =====================================
# NAGIOS CONFIGURATION
# =====================================

# Set to True once the server and SSH user below are filled in
NAGIOS_ENABLED = True

NAGIOS_SERVER = "172.29.103.66"

NAGIOS_SSH_USER = "bhupesh.dangi"

NAGIOS_SOURCE_PATH = "/usr/local/nagios/etc/objects/hostsdir"

NAGIOS_LOCAL_PATH = str(Path(__file__).resolve().parent / "nagios_hosts")


# =====================================
# ZABBIX CONFIGURATION
# =====================================

# Set to True once the URL below is filled in
ZABBIX_ENABLED = True

ZABBIX_URL = "http://172.29.130.13/zabbix/api_jsonrpc.php"

# Read from the environment so the token is never saved in the code
#ZABBIX_API_TOKEN = os.environ.get("ZABBIX_API_TOKEN", "")
ZABBIX_API_TOKEN = "54c24231ea87956e3adb09f8b0af63ba6b6bacec1599714413651cb503f9d14c"
