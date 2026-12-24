import ipaddress

from config import NETWORKS


def get_status(reachable, sources):
    """sources: one True/False per enabled monitoring system."""

    if not sources:
        return "Not Checked"

    if not reachable or not any(sources):
        return "Critical"

    return "Healthy" if all(sources) else "Warning"


def compare_results(reachable_ips, nagios_ips, zabbix_ips):
    """Compare ping results with each inventory. None = source disabled."""

    networks = [ipaddress.ip_network(n, strict=False) for n in NETWORKS]
    reachable_ips = set(reachable_ips)

    # Monitored IPs outside NETWORKS were never pinged, so leave them out
    monitored_ips = {
        ip for ip in (nagios_ips or set()) | (zabbix_ips or set())
        if any(ipaddress.ip_address(ip) in network for network in networks)
    }

    results = []

    for ip in sorted(reachable_ips | monitored_ips, key=ipaddress.ip_address):

        reachable = ip in reachable_ips
        in_nagios = None if nagios_ips is None else ip in nagios_ips
        in_zabbix = None if zabbix_ips is None else ip in zabbix_ips

        results.append({
            "ip": ip,
            "reachable": reachable,
            "nagios": in_nagios,
            "zabbix": in_zabbix,
            "status": get_status(
                reachable,
                [s for s in (in_nagios, in_zabbix) if s is not None]
            )
        })

    return results
