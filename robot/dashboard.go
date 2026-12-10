// Sample the UPS once per interval, independently of connected browsers.
// Serve a timestamped snapshot or an explicit unavailable state on read failure.
package main

import (
	"context"
	_ "embed"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"sync"
	"time"
)

//go:embed dashboard.html
var page string

type dashboard struct {
	mu     sync.RWMutex
	sample []byte
}

func (d *dashboard) poll(ctx context.Context, read func(context.Context) ([]byte, error)) {
	tick := time.NewTicker(time.Second)
	defer tick.Stop()
	for {
		deadline, cancel := context.WithTimeout(ctx, 5*time.Second)
		sample, err := read(deadline)
		cancel()
		if err != nil || !json.Valid(sample) {
			log.Printf("UPS reading unavailable: %v", err)
			sample = nil
		}
		d.mu.Lock()
		d.sample = sample
		d.mu.Unlock()
		select {
		case <-ctx.Done():
			return
		case <-tick.C:
		}
	}
}

func (d *dashboard) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		fmt.Fprint(w, page)
	})
	mux.HandleFunc("GET /api/battery", func(w http.ResponseWriter, r *http.Request) {
		d.mu.RLock()
		sample := d.sample
		d.mu.RUnlock()
		w.Header().Set("Cache-Control", "no-store")
		w.Header().Set("Content-Type", "application/json")
		if len(sample) == 0 {
			w.WriteHeader(http.StatusServiceUnavailable)
			fmt.Fprint(w, `{"error":"UPS unavailable"}`)
			return
		}
		w.Write(sample)
	})
	return mux
}
