import re
import ipaddress

from pathlib import Path


from config import NAGIOS_LOCAL_PATH


def get_nagios_ips():

    directory = Path(NAGIOS_LOCAL_PATH)

    if not directory.exists():
        raise FileNotFoundError("Nagios directory not found.")

    nagios_ips = set()

    cfg_files = list(directory.rglob("*.cfg"))

    if not cfg_files:
        raise RuntimeError("No Nagios configuration files found.")

    for file in cfg_files:

        content = file.read_text(errors="ignore")

        host_blocks = re.findall(
            r"define\s+host\s*\{(.*?)\}",
            content,
            re.DOTALL | re.IGNORECASE
        )

        for block in host_blocks:

            match = re.search(
                r"^\s*address\s+(\S+)",
                block,
                re.MULTILINE | re.IGNORECASE
            )

            if match:

                ip = match.group(1).strip()

                try:
                    ipaddress.ip_address(ip)
                    nagios_ips.add(ip)

                except ValueError:
                    continue

    print(f"Nagios IPs discovered: {len(nagios_ips)}")

    return nagios_ips
