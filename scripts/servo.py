"""Set or disable one servo output on the robot's single PCA9685.
Use bus 1 and the verified all-call address to avoid the shared address 0x40.
Accept pulse widths or a sequence of calibrated signed angles.
"""

import argparse
import csv
import fcntl
import math
import sys
import time


BUS = 1
ADDRESS = 0x70
MODE1 = 0x00
MODE2 = 0x01
ALLCALLADR = 0x05
PRE_SCALE = 0xFE
SLEEP = 0x10
AUTO_INCREMENT = 0x20
FULL_OFF = 0x10
# 25 MHz nominal oscillator, 50 Hz servo frame.
PRESCALE_50_HZ = 121
# The chassis frame has mechanical stops just beyond these joint angles.
FRAME_LIMIT_DEG = 90
CHANNEL_0_PULSE_LIMITS = (737, 2811)


def channel_register(channel):
    return 0x06 + 4 * channel


def configure(bus, channel, ticks):
    mode = bus.read_byte_data(ADDRESS, MODE1)
    if bus.read_byte_data(ADDRESS, ALLCALLADR) != ADDRESS << 1 or not mode & 1:
        raise ValueError("Unexpected all-call configuration")
    if mode & 0x40 or bus.read_byte_data(ADDRESS, MODE2) != 0x04:
        raise ValueError("Expected internal clock and default output mode")

    register = channel_register(channel)
    if ticks is None:
        bus.write_byte_data(ADDRESS, register + 3, FULL_OFF)
        return

    sleeping = bool(mode & SLEEP)
    prescale = bus.read_byte_data(ADDRESS, PRE_SCALE)
    if sleeping:
        for other in range(16):
            if other != channel and not bus.read_byte_data(ADDRESS, channel_register(other) + 3) & FULL_OFF:
                raise ValueError("Waking the board could activate another configured output")
    elif prescale != PRESCALE_50_HZ:
        raise ValueError("Controller is active at a different frequency")

    if prescale != PRESCALE_50_HZ:
        bus.write_byte_data(ADDRESS, PRE_SCALE, PRESCALE_50_HZ)
    # Preserve ALLCALL and avoid triggering the write-one RESTART command.
    mode = (mode | AUTO_INCREMENT) & 0x7F
    if not bus.read_byte_data(ADDRESS, MODE1) & AUTO_INCREMENT:
        bus.write_byte_data(ADDRESS, MODE1, mode)
    bus.write_i2c_block_data(ADDRESS, register, [0, 0, ticks & 0xFF, ticks >> 8])
    if sleeping:
        bus.write_byte_data(ADDRESS, MODE1, mode & ~SLEEP)
        time.sleep(0.001)
        if bus.read_byte_data(ADDRESS, MODE1) & 0x80:
            bus.write_byte_data(ADDRESS, MODE1, (mode & ~SLEEP) | 0x80)


def calibration_points(path, channel):
    endpoints = [(-FRAME_LIMIT_DEG, CHANNEL_0_PULSE_LIMITS[0]), (FRAME_LIMIT_DEG, CHANNEL_0_PULSE_LIMITS[1])]
    if path is None:
        if channel == 0:
            return endpoints
        raise ValueError(f"Channel {channel} requires a --calibration CSV")
    points = []
    with open(path, newline="", encoding="utf-8") as file:
        rows = csv.DictReader(file)
        if rows.fieldnames != ["channel", "angle_deg", "pulse_us"]:
            raise ValueError("Expected CSV header channel,angle_deg,pulse_us")
        for row in rows:
            if int(row["channel"]) == channel:
                angle = float(row["angle_deg"])
                pulse = int(row["pulse_us"])
                if not math.isfinite(angle) or pulse <= 0:
                    raise ValueError("Invalid calibration angle or pulse")
                points.append((angle, pulse))
    points.sort()
    if channel == 0 and points != endpoints:
        raise ValueError("Channel 0 calibration must match its two built-in endpoints")
    return points


def calibrated_pulses(path, channel, angles):
    points = calibration_points(path, channel)
    if len(points) < 2:
        raise ValueError(f"Need at least two measured positions for channel {channel}")
    increasing = points[-1][1] > points[0][1]
    segments = list(zip(points, points[1:]))
    for (a, p), (b, q) in segments:
        if a == b or p == q or (q > p) != increasing:
            raise ValueError("Calibration must have distinct angles and monotonic pulses")
    pulses = []
    for angle in angles:
        if not -FRAME_LIMIT_DEG <= angle <= FRAME_LIMIT_DEG:
            raise ValueError(f"Joint angle must be within ±{FRAME_LIMIT_DEG}° (metal frame stops)")
        for (a, p), (b, q) in segments:
            if a <= angle <= b:
                pulses.append(round(p + (angle - a) / (b - a) * (q - p)))
                break
        else:
            raise ValueError(f"{angle} degrees is outside the measured range for channel {channel}")
    return pulses


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", type=int, choices=range(16), metavar="CHANNEL")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--pulse-us", type=int, help="pulse in microseconds within the selected channel limits")
    action.add_argument("--off", action="store_true", help="disable pulses on this channel")
    action.add_argument("--degrees", type=float, nargs="+", metavar="ANGLE",
                        help="calibrated angles, one second apart")
    parser.add_argument("--calibration", metavar="CSV", help="measured channel,angle_deg,pulse_us table")
    parser.add_argument("--dry-run", action="store_true", help="preview without opening I²C")
    args = parser.parse_args()
    pulses = [args.pulse_us]
    if args.degrees is not None:
        pulses = calibrated_pulses(args.calibration, args.channel, args.degrees)
    elif args.pulse_us is not None:
        low, high = CHANNEL_0_PULSE_LIMITS if args.channel == 0 else (1000, 2000)
        if not low <= args.pulse_us <= high:
            parser.error(f"--pulse-us for channel {args.channel} must be between {low} and {high}")

    commands = []
    for pulse in pulses:
        ticks = None
        description = "pulses off"
        if pulse is not None:
            ticks = round(pulse * 25 / (PRESCALE_50_HZ + 1))
            if not 1 <= ticks <= 4095:
                parser.error(f"{pulse} us cannot be represented as a 12-bit PWM pulse")
            description = f"{pulse} us ({ticks} ticks at nominal 50 Hz)"
        commands.append((ticks, description))
    if args.dry_run:
        for _, description in commands:
            print(f"Preview: channel {args.channel}, {description}")
        return

    from smbus import SMBus

    with open("/dev/i2c-1", "rb", buffering=0) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        bus = SMBus(BUS)
        try:
            for index, (ticks, description) in enumerate(commands):
                if index:
                    time.sleep(1)
                configure(bus, args.channel, ticks)
                print(f"Applied: channel {args.channel}, {description}", flush=True)
        finally:
            bus.close()


if __name__ == "__main__":
    try:
        main()
    except (ImportError, OSError, ValueError) as error:
        sys.exit(f"Servo command failed: {error}")
    except KeyboardInterrupt:
        print("Servo command interrupted.", file=sys.stderr)
        sys.exit(130)
