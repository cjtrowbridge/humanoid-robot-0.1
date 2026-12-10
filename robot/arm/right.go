// Package arm controls the robot's right arm on servo channel 0.
// The hardware driver applies the confirmed endpoints and produces one command.
package arm

import (
	"context"
	"fmt"
	"math"

	hardware "github.com/cjtrowbridge/humanoid-robot-0.1/scripts"
)

type Right struct {
	Pi hardware.Pi
}

func (arm Right) SetDegrees(ctx context.Context, degrees float64) error {
	if math.IsNaN(degrees) || degrees < -90 || degrees > 90 {
		return fmt.Errorf("right-arm angle must be within ±90 degrees")
	}
	return arm.Pi.RightArm(ctx, degrees)
}
