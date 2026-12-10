"""Read one UPS HAT (E) telemetry sample on the robot.
Report pack charge and net current direction from bus 1, address 0x2D.
Exit with an error when the gauge cannot provide a valid reading.
"""

import argparse
import json
from datetime import datetime, timezone
from socket import gethostname
from struct import error as StructError
from struct import unpack
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit a machine-readable sample")
    args = parser.parse_args()
    from smbus import SMBus

    bus = SMBus(1)
    try:
        raw = bus.read_i2c_block_data(0x2D, 0x20, 6)
        voltage_mv, current_ma, percent = unpack("<HhH", bytes(raw))
    finally:
        bus.close()
    if percent > 100 or voltage_mv == 0:
        raise ValueError("invalid pack voltage or charge percentage")

    status = "idle"
    if current_ma > 0:
        status = "charging"
    elif current_ma < 0:
        status = "discharging"
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if args.json:
        print(json.dumps({"percent": percent, "status": status, "voltage_mv": voltage_mv,
                          "current_ma": current_ma, "sampled_at": timestamp}))
        return
    print(f"Telemetry report | {gethostname()} | {timestamp}")
    print(f"UPS battery: {percent}% ({status})")
    print(f"Pack: {voltage_mv / 1000:.3f} V, {current_ma:+d} mA")


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, ValueError, StructError) as error:
        sys.exit(f"UPS telemetry unavailable: {error}")
    except KeyboardInterrupt:
        sys.exit(130)
