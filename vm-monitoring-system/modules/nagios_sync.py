import subprocess

from pathlib import Path


from config import (
    NAGIOS_SERVER,
    NAGIOS_SSH_USER,
    NAGIOS_SOURCE_PATH,
    NAGIOS_LOCAL_PATH
)


def sync_nagios_hosts():

    # Source directory on Nagios server
    source = (
        f"{NAGIOS_SSH_USER}@{NAGIOS_SERVER}:"
        f"{NAGIOS_SOURCE_PATH}"
    )

    # Local destination directory
    destination = NAGIOS_LOCAL_PATH + "/"

    # Create destination directory if it doesn't exist
    Path(NAGIOS_LOCAL_PATH).mkdir(
        parents=True,
        exist_ok=True
    )

    # RSYNC command
    command = [
        "rsync",
        "-az",
        "--timeout=60",
        # Remove local .cfg files that no longer exist on the server.
        # This only deletes from the local copy, never from the server.
        "--delete",
        # Copy only .cfg files (in all subfolders). Other files are not used,
        # and unreadable ones would make the whole sync fail.
        "--include=*/",
        "--include=*.cfg",
        "--exclude=*",
        "--",
        source,
        destination
    ]

    try:

        print("Starting Nagios configuration synchronization...")

        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=120
        )

        if result.returncode == 0:

            print("Nagios configuration synchronized successfully.")

            print(result.stdout)

            return True

        else:

            raise RuntimeError(
                f"RSYNC failed: {result.stderr}"
            )

    except subprocess.TimeoutExpired:

        raise RuntimeError(
            "Nagios RSYNC operation timed out."
        )

    except FileNotFoundError:

        raise RuntimeError(
            "RSYNC command not found. Install rsync first."
        )

    except OSError as error:

        raise RuntimeError(
            f"RSYNC execution error: {error}"
        )
