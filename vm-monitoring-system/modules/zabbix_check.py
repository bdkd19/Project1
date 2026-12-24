import ipaddress

import requests

from config import ZABBIX_API_TOKEN, ZABBIX_URL


def get_zabbix_ips():
    """Return the interface IPs of all enabled Zabbix hosts."""

    if not ZABBIX_API_TOKEN:
        raise RuntimeError("ZABBIX_API_TOKEN environment variable is not set.")

    # Zabbix 6.2 takes the token in the "auth" field. From 7.2 on, send it
    # as an "Authorization: Bearer" header instead.
    response = requests.post(
        ZABBIX_URL,
        json={
            "jsonrpc": "2.0",
            "method": "host.get",
            "params": {
                "output": ["hostid"],
                "selectInterfaces": ["ip"],
                "filter": {"status": 0}
            },
            "auth": ZABBIX_API_TOKEN,
            "id": 1
        },
        timeout=30
    )
    response.raise_for_status()

    data = response.json()

    if "error" in data:
        raise RuntimeError(f"Zabbix API error: {data['error']}")

    zabbix_ips = set()

    for host in data["result"]:
        for interface in host["interfaces"]:
            try:
                zabbix_ips.add(str(ipaddress.ip_address(interface["ip"])))
            except ValueError:
                continue

    return zabbix_ips
