// Command robot serves live UPS telemetry and runs explicit right-arm commands.
// The HTTP server is read-only. Starting it samples the battery once per second.
package main

import (
	"context"
	"flag"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"strconv"
	"time"

	"github.com/cjtrowbridge/humanoid-robot-0.1/robot/arm"
	hardware "github.com/cjtrowbridge/humanoid-robot-0.1/scripts"
)

func run() error {
	remote := flag.Bool("ssh", false, "access pi5robot over SSH from the workstation")
	addr := flag.String("listen", "0.0.0.0:8080", "dashboard listen address")
	flag.Parse()
	pi := hardware.Pi{SSH: *remote}
	if flag.NArg() > 0 {
		if flag.NArg() != 2 || flag.Arg(0) != "right-arm" {
			return fmt.Errorf("usage: robot [flags] [right-arm DEGREES]")
		}
		angle, err := strconv.ParseFloat(flag.Arg(1), 64)
		if err != nil {
			return err
		}
		ctx, cancel := context.WithTimeout(context.Background(), 8*time.Second)
		defer cancel()
		right := arm.Right{Pi: pi}
		err = right.SetDegrees(ctx, angle)
		if err == nil {
			fmt.Printf("Right arm commanded to %g°\n", angle)
		}
		return err
	}
	listener, err := net.Listen("tcp4", *addr)
	if err != nil {
		return err
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	dash := &dashboard{}
	go dash.poll(ctx, pi.Battery)
	server := http.Server{Handler: dash.routes(), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("Robot dashboard listening on http://%s", listener.Addr())
	return server.Serve(listener)
}

func main() {
	err := run()
	if err != nil {
		log.Print(err)
		os.Exit(1)
	}
}
