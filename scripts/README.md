# Host scripts

- `bootstrap.py`: dispatches to the selected bootstrap version.
- `bootstrap-v1.py`: checks the framework pin, PyYAML and the staged source hook.
- `deploy.sh`: runs bootstrap and streams the telemetry reader to the Pi over SSH.
- `servo.py`: Sets or disables one PWM channel on the robot's single servo HAT.
- `telemetry.py`: Reads the UPS pack and reports charge percentage and net current direction.
- `hardware.go`: Embeds the verified Pi drivers for the Go service and dispatches them locally or over SSH.
- `build-robot.sh`: Builds the Go service after bootstrap and the mandatory source check.
