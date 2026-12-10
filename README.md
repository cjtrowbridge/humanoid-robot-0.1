# humanoid-robot-0.1

The canonical robot pipeline checks local prerequisites and reads live UPS telemetry over SSH. Robot deployment is deferred.

## Entry points

- **Deploy to robot** is the VS Code Run/Debug action and task. From a terminal, use `bash scripts/deploy.sh`. Each run finishes with a timestamped UPS report showing battery percentage, charging/discharging/idle status, voltage and signed current. Run it again for a fresh reading. An SSH or gauge failure returns a nonzero exit status. The separate servo battery requires an external meter.
- **Check bootstrap** runs `python3 scripts/bootstrap.py --check` and reports missing prerequisites without repairs.
- **Apply bootstrap** runs `python3 scripts/bootstrap.py`. It initializes a missing pinned submodule, checks PyYAML 6 and installs the staged source-governance hook in the checkout.
- **Build robot service** runs `bash scripts/build-robot.sh` with Go 1.22+ on PATH or under `.agentic-pipelines/go`. The executable is written to `.agentic-pipelines/bin/robot`.

## Robot service

Run `.agentic-pipelines/bin/robot -ssh` on the workstation to serve the dashboard at **http://localhost:8080/** using the existing SSH alias. Other LAN clients can open the workstation’s address on port 8080. The service binds to `0.0.0.0:8080` by default. Use `-listen 127.0.0.1:8080` for local access only.

On the Pi, run the ARM64 build without `-ssh` to use its local I²C bus. Build it from the workstation with `GOOS=linux GOARCH=arm64 bash scripts/build-robot.sh`; on an x86 workstation this writes `.agentic-pipelines/bin/robot-linux-arm64`. The Go binary embeds the existing Python hardware drivers and requires Python 3 with SMBus on the Pi. The server polls once per second, shares each sample across browsers, and reports unavailable telemetry when a read fails. The dashboard and `GET /api/battery` expose the UPS battery. The servo battery has no onboard gauge.

The right-arm package controls the calibrated channel 0 joint. To explicitly command an angle from the workstation, use `.agentic-pipelines/bin/robot -ssh right-arm DEGREES` with a value between −90 and +90. Starting the dashboard only reads battery telemetry.

## Local setup

Use Linux with Bash, Git and Python 3.10 or later. Bootstrap can use an existing PyYAML 6 installation. If missing, it uses Python's venv and pip to install it under `.agentic-pipelines/venv`. The setup uses the current user's permissions.

For a fresh checkout run **Apply bootstrap**. The deployment scaffold needs no inference service. If model stages are added later, copy `api.sample.yaml` to ignored `api.yaml` and configure local values following the [local inference playbook](agentic-pipelines/playbooks/how_to_configure_local_inference.md).

## Chassis hardware

Inventory checked on **2026-12-06** over Wi-Fi with Ethernet unplugged. The chassis has two battery packs. The UPS supplies the Pi, and a **7.4 V nominal** pack connects to the servo controller’s `VIN`. Their regulated 5 V outputs can share a rail through the servo HAT’s power link. Only the UPS pack has a software-readable fuel gauge.

| Component | Installed hardware and verification |
|---|---|
| Computer | Raspberry Pi 5 Model B Rev 1.1, about 15 GiB of RAM visible to Linux. Debian 13 (trixie), kernel `6.18.65+rpt-rpi-2712`. |
| Boot storage | 238.3 GiB microSD at `/dev/mmcblk0`. Partition 1 mounts at `/boot/firmware`, partition 2 at `/`. |
| Servo controller | 16-channel, 12-bit PCA9685 with right-angle headers, channels 0–15. Controller registers verified. The chassis uses [Deegoo-FPV MG996R positional servos](https://www.amazon.com/dp/B0BMM1G74B). Channel 0 controls the right arm using the calibrated endpoints below. Other channel assignments are unverified. [Installed Servo Driver HAT (B)](https://www.amazon.com/dp/B0DY82GDVD) |
| PCIe expansion | Two-port ASMedia ASM1182e switch. One M.2 slot holds the LLM8850 accelerator, which enumerates as an Axera device at Gen 2 ×1 (5.0 GT/s). The other branch has no enumerated endpoint. No NVMe disk appeared. [Installed Waveshare dual M.2 HAT+](https://www.waveshare.com/pcie-to-2-ch-m.2-hat-plus.htm) |
| Pi power | UPS HAT (E) for four 21700 cells. Verified pack current, charge, voltage and all four cell readings. Charging, power-source switchover and automatic low-battery shutdown have not been tested. [Installed UPS](https://www.amazon.com/dp/B0DLW2G9K6) · [UPS hardware guide](https://docs.waveshare.com/UPS-HAT-E) |

### SSH and network addresses

From the workstation, run `ssh pi5robot`. The alias uses `HostName pi5robot.local`, user `cj`, port 22, `HostKeyAlias pi5robot`, `IdentitiesOnly yes` and `IdentityFile ~/.ssh/id_ed25519_pi5robot`. The workstation includes `~/.ssh/config.d/pi5robot.conf` from `~/.ssh/config`. The recorded ED25519 host fingerprint is `SHA256:HtBK1k2VoGG+VSw+atnD7ZO9mjnwapTeSn9+Vnv53+0`. On a new workstation, verify it on the Pi with `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` before trusting the host. To authorize a workstation key, install its **public** half with `ssh-copy-id -i ~/.ssh/id_ed25519_pi5robot.pub cj@pi5robot.local`.

| Interface | MAC | Last observed LAN address |
|---|---|---|
| Wi-Fi `wlan0` | `2c:cf:67:c6:0d:3e` | `192.168.1.110/24`, link-local IPv6 `fe80::2ecf:67ff:fec6:d3e` |
| Ethernet `eth0` | `2c:cf:67:c6:0d:3d` | `192.168.1.107/24` while plugged in, currently no carrier |
| LAN gateway | | `192.168.1.1`. The workstation used `192.168.1.133` during testing. |

IPv4 addresses come from DHCP. The saved WPA2 network is **The Lodge**, profile `netplan-wlan0-The Lodge`, UUID `413a6138-0c22-3ea5-8758-981afc8462d0`. Autoconnect is enabled and the band and BSSID are unrestricted. The verified connection used BSSID `38:8B:59:D7:24:D8` at 5745 MHz. A nearby 2.4 GHz radio for the same SSID advertised `38:8B:59:D7:24:DC` at 2462 MHz. Reconnection across a reboot remains untested.

From the workstation, use `getent ahostsv4 pi5robot.local` to resolve the current address and `ssh -o BatchMode=yes pi5robot hostname` to test key-based access. Run the following on the Pi to verify the active route and radio.

```sh
ip -br address
ip -4 route
nmcli -f DEVICE,STATE,CONNECTION device
nmcli -f IN-USE,SSID,BSSID,FREQ,SIGNAL device wifi list --rescan no
ping -I wlan0 -c 3 192.168.1.1
```

To restore autoconnect or retry the saved profile, use the following from the Pi console or an independent connection. Verify the resulting BSSID with the scan above. Earlier 5 GHz attempts timed out during association, then the same access point accepted the saved credentials.

```sh
sudo nmcli connection modify 'netplan-wlan0-The Lodge' connection.autoconnect yes
sudo nmcli --wait 40 connection up id 'netplan-wlan0-The Lodge' ifname wlan0
journalctl -b -u NetworkManager -u wpa_supplicant --no-pager | tail -60
```

After Ethernet was unplugged, the workstation briefly cached the Wi-Fi IP against the Ethernet MAC. If that recurs, check `ip neigh show to 192.168.1.110` **on the workstation**. If it shows the Ethernet MAC, clear that one entry with `sudo ip neigh del 192.168.1.110 dev enp5s0` (substitute the interface from `ip route get 192.168.1.110`), then retry SSH.

### GPIO I²C setup and address map

Run the remaining commands **on the Pi**. The HATs use bus 1, `/dev/i2c-1`, on GPIO2/SDA and GPIO3/SCL (physical pins 3 and 5). Buses 13 and 14 also enumerate. The user `cj` belongs to the `i2c` group. Check with `id`, `ls -l /dev/i2c-1` and `/usr/sbin/i2cdetect -l`.

To reproduce the installed configuration on Raspberry Pi OS with `raspi-config`:

```sh
sudo raspi-config nonint do_i2c 0
sudo modprobe i2c-dev
test -e /dev/i2c-1 || sudo dtparam i2c_arm=on
sudo apt-get install --no-install-recommends i2c-tools python3-smbus
grep '^dtparam=i2c_arm=' /boot/firmware/config.txt
```

The boot setting is `dtparam=i2c_arm=on`. Addresses below are **7-bit** addresses.

| Address | Device and access |
|---|---|
| `0x2D` | UPS HAT (E) controller. Use this address for pack, cell and USB-C telemetry. |
| `0x40` | Shared default of the servo PCA9685 and the M.2 board's INA219 input power monitor. Reads here differed from the servo's all-call register signature. Keep drivers and writes off this address while both devices share it. |
| `0x70` | PCA9685 all-call address. Verified register reads on this stack. Software using it must preserve the MODE1 ALLCALL bit, including during initialization. Writes address every enabled PCA9685 on the bus. |
| `0x41` | Unoccupied during checks, as were `0x42` and `0x43`. A possible individual servo address after a hardware address change. |

**Independent M.2 power monitoring** requires resolving the shared address. Waveshare documents soldered address resistors on these boards. For example, changing the servo A0 strap for address `0x41` leaves the INA219 at `0x40`. Confirm the pads against the exact board revision before rework, with the Pi, UPS output and servo battery disconnected. Afterward, check the servo signature at the new address before using the manufacturer's INA219 reader. The INA219 measures the M.2 board's 5 V input. [Servo HAT address selection](https://www.waveshare.com/wiki/Servo_Driver_HAT) · [M.2 HAT power monitoring](https://www.waveshare.com/wiki/PCIe_TO_2-CH_M.2_HAT%2B)

### Servo controller and 7.4 V battery

The green `VIN/GND` terminal accepts **6–12 V**. The onboard regulator provides 5 V at up to 3 A total. Waveshare documents a separate **0 Ω power link** for isolating the servo supply when the Pi has its own power. The Pi stayed powered after the UPS was switched off until the servo battery was disconnected. This is consistent with the link (R17 on the published schematic) being fitted. Its state has not been verified by an unpowered continuity measurement. With the link fitted, the UPS can also supply the servos. Check the exact board's power wiring before loading the servos. The servo HAT has no VIN telemetry. Measure actual voltage with a multimeter across `VIN` and `GND`, or put an inline DC wattmeter in the servo battery lead to measure load. [Servo HAT hardware guide](https://www.waveshare.com/wiki/Servo_Driver_HAT) · [Schematic](https://files.waveshare.com/upload/a/a2/Servo_Driver_HAT_Schematic_.pdf)

Read the controller settings without producing motion:

```sh
for reg in 0x00 0x01 0x05 0xfe; do
    /usr/sbin/i2cget -y 1 0x70 "$reg" b
done
```

Observed values in order were `0x11` (MODE1, asleep with ALLCALL enabled), `0x04` (MODE2), `0xE0` (the all-call address in shifted register form) and `0x1E` (frequency prescaler). The prescaler in a sleeping controller does not establish an active servo waveform.

For future motion setup, select the servo manufacturer's refresh rate and calibrated pulse limits. All 16 channels share one frequency. Set PRE_SCALE while MODE1.SLEEP is set, preserve ALLCALL if using `0x70`, then follow the oscillator wake and restart sequence. With the nominal 25 MHz oscillator, `prescale = round(25_000_000 / (4096 × frequency_Hz)) − 1`. At 50 Hz this gives `121`. Each channel's four ON/OFF count bytes start at `0x06 + 4 × channel`. Pulse width in ticks is approximately `round(pulse_us × frequency_Hz × 4096 / 1_000_000)`. Choose a known unloaded channel and verify its model, neutral and travel limits before commanding motion. No chassis-specific pulse limits have been established. [PCA9685 register map and sequencing](https://www.nxp.com/docs/en/data-sheet/PCA9685.pdf)

#### Set one servo output

From the workstation repository root, use the manual command below for the current **single-HAT** wiring. SSH streams the script to the Pi and uses its installed Python SMBus binding. Choose a verified channel and a pulse width appropriate to that servo and linkage. The example uses channel 0 and 1500 µs only to illustrate the syntax.

```sh
python3 scripts/servo.py 0 --pulse-us 1500 --dry-run
ssh pi5robot python3 - 0 --pulse-us 1500 < scripts/servo.py
ssh pi5robot python3 - 0 --off < scripts/servo.py
```

The second command can move the joint immediately. The PCA9685 continues sending the selected pulse after SSH exits. The third command disables that channel's pulses, which can release holding torque. Direct pulse commands accept 737–2811 µs on channel 0 and 1000–2000 µs on channels 1–15 at nominal 50 Hz. Mechanical travel limits can be narrower. First use initializes the sleeping controller only when every other channel is disabled. An active controller at another frequency causes the command to stop. Revisit addressing before adding another PCA9685 because this version uses the shared all-call address.

Channel 0 has its confirmed endpoints built in. For degree commands on other channels, measure the horn from the midpoint of its physical travel. Record at least two measured **(angle, pulse)** pairs for each channel in a CSV with header `channel,angle_deg,pulse_us`. Include a measured zero and points on both sides to capture an uneven response. Store the CSV on the Pi when streaming the script over SSH. Degree commands must stay within **−90° to +90°** because the metal frame has stops just beyond those angles. The script checks the entire sequence before applying any output. The script interpolates between calibration points. Channel 0 uses two operator-selected endpoints: −90° at 737 µs and +90° at 2811 µs, giving 0° at 1774 µs. These values already incorporate the previous trim. The three-wire servo provides no shaft-angle feedback.

Preview channel 0’s calibrated center:

```sh
ssh pi5robot python3 - 0 --degrees 0 --dry-run < scripts/servo.py
```

Channel 0 bench observations are approximate joint angles relative to the midpoint of unpowered travel. On the latest increasing sweep the operator observed +3° at 1807 µs, +11° at 1900 µs, +21° at 2000 µs and +23° at 2050 µs. Earlier bench readings included −8° at 1667 µs and −21° at 1500 µs. The [active calibration](servo-calibration.csv) now uses the two operator-selected endpoints. Earlier readings were −11° at 1500 µs and +11° at 2000 µs. Across the six latest observations, a linear fit gives about 12.2 µs per degree (R² = 0.998).

### UPS battery and USB-C telemetry

The following reads the UPS in one sample. Words are little-endian. Positive pack current means charging and negative means discharging. These values belong to the UPS battery circuit. The separate servo battery requires its own measurement. [UPS register reference](https://www.waveshare.com/wiki/UPS_HAT_%28E%29_Register)

```sh
python3 - <<'PY'
from struct import calcsize, unpack
from smbus import SMBus

bus = SMBus(1)

def read(register, layout):
    data = bus.read_i2c_block_data(0x2D, register, calcsize(layout))
    return unpack(layout, bytes(data))

try:
    usb_mv, usb_ma, usb_mw = read(0x10, "<HhH")
    pack_mv, pack_ma, percent, remaining_mah = read(0x20, "<HhHH")
    cells_mv = read(0x30, "<4H")
    print(f"USB-C: {usb_mv} mV, {usb_ma} mA, {usb_mw} mW")
    print(f"UPS pack: {pack_mv} mV, {pack_ma:+d} mA, {percent}%, {remaining_mah} mAh")
    print("Cells (mV):", *cells_mv)
finally:
    bus.close()
PY
```

The December 6 sample showed **15.861 V, −356 mA, 71%, 3397 mAh** and cell voltages of **3962, 3965, 3969 and 3965 mV**. USB-C reported zero input at that moment. Charge percentage and capacity are gauge estimates. Re-run the reader to check present conditions. `vcgencmd get_throttled` returned `0x0` on the Pi. UPS register `0x01` controls a timed power cut, so keep it out of telemetry checks. [Waveshare UPS operating guide](https://docs.waveshare.com/UPS-HAT-E-Tutorials-Raspberry-Pi)

### PCIe topology and storage checks

| PCI address | Function |
|---|---|
| `0001:00:00.0` | BCM2712 root bridge for the external link, ID `14e4:2712` |
| `0001:01:00.0` | ASM1182e upstream switch port, ID `1b21:1182` |
| `0001:02:03.0`, `0001:02:07.0` | Downstream bridge ports. The first led to bus 03, the second to bus 04. |
| `0001:03:00.0` | LLM8850 (owner-confirmed model). Linux enumerated its Axera endpoint, ID `1f4b:0650`, revision 01. No kernel driver was bound at inspection. Inference remains untested. |
| `0002:00:00.0` → `0002:01:00.0` | Onboard BCM2712 bridge to RP1 (`1de4:0001`), separate from the M.2 expansion path. |

```sh
lspci -t
lspci -Dnnk
cat /sys/bus/pci/devices/0001:03:00.0/current_link_{speed,width}
lsblk -o NAME,SIZE,MODEL,TRAN,MOUNTPOINTS
findmnt /
```

The external switch and populated branch already negotiated the HAT's supported **Gen 2 ×1** mode. Run `lspci -Dnnk -s 0001:03:00.0` to check the LLM8850's PCI ID and kernel driver binding. Use `lsblk` to check for a block device if an SSD is fitted. The current system boots from microSD. [Waveshare PCIe setup guide](https://www.waveshare.com/wiki/PCIe_TO_2-CH_M.2_HAT%2B)
