# Robot service

- `main.go`: Starts the read-only dashboard or issues an explicit right-arm command.
- `dashboard.go`: Samples the UPS and serves the latest sample to browsers.
- `dashboard.html`: Displays battery charge and current direction, refreshing every second.
