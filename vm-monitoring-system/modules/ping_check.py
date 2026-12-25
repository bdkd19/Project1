import ipaddress
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

from config import NETWORKS, PING_TIMEOUT, MAX_WORKERS


def ping_ip(ip, count):
    # Pings are 0.5 seconds apart. One reply is enough, so with two pings a
    # single lost packet does not mark the IP as unreachable.
    try:
        result = subprocess.run(
            ["ping", "-n", "-c", str(count), "-i", "0.5", "-W", str(PING_TIMEOUT), ip],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=PING_TIMEOUT + 2
        )

        return result.returncode == 0

    except (subprocess.TimeoutExpired, OSError):
        return False


def scan_networks(ping_count=2):
    all_ips = set()

    for network in NETWORKS:
        subnet = ipaddress.ip_network(network, strict=False)

        for ip in subnet.hosts():
            all_ips.add(str(ip))

    reachable_ips = []

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:

        tasks = {
            executor.submit(ping_ip, ip, ping_count): ip
            for ip in all_ips
        }

        for future in as_completed(tasks):
            ip = tasks[future]

            if future.result():
                reachable_ips.append(ip)

    return sorted(reachable_ips, key=ipaddress.ip_address)
