// Package hardware runs the same board drivers as the manual robot commands.
// Embedded drivers use the Pi's Python SMBus installation locally or over SSH.
package hardware

import (
	"context"
	_ "embed"
	"fmt"
	"os/exec"
	"strings"
)

//go:embed servo.py
var servo string

//go:embed telemetry.py
var telemetry string

type Pi struct {
	SSH bool
}

func (p Pi) run(ctx context.Context, script string, args ...string) ([]byte, error) {
	name := "python3"
	argv := []string{"-"}
	if p.SSH {
		name = "ssh"
		argv = []string{"-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=4", "pi5robot", "python3", "-"}
	}
	argv = append(argv, args...)
	cmd := exec.CommandContext(ctx, name, argv...)
	cmd.Stdin = strings.NewReader(script)
	out, err := cmd.Output()
	failure, ok := err.(*exec.ExitError)
	if ok {
		return nil, fmt.Errorf("%w: %s", err, strings.TrimSpace(string(failure.Stderr)))
	}
	return out, err
}

func (p Pi) Battery(ctx context.Context) ([]byte, error) {
	return p.run(ctx, telemetry, "--json")
}

// RightArm sends one numeric position on the verified channel 0 wiring.
func (p Pi) RightArm(ctx context.Context, degrees float64) error {
	_, err := p.run(ctx, servo, "0", "--degrees", fmt.Sprintf("%g", degrees))
	return err
}
