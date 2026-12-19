package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

var (
	oldDigest = "sha256:" + strings.Repeat("a", 64)
	newDigest = "sha256:" + strings.Repeat("b", 64)
)

// fakeRegistry answers like gcr.io. Version 4.10.0 is stable, 4.9.0 is older.
func fakeRegistry(t *testing.T, withTagList bool) {
	t.Helper()
	digests := map[string]string{"4.9.0": oldDigest, "4.10.0": newDigest, "stable": newDigest}

	mux := http.NewServeMux()
	mux.HandleFunc("HEAD /manifests/{reference}", func(w http.ResponseWriter, r *http.Request) {
		digest, found := digests[r.PathValue("reference")]
		if !found || !strings.Contains(r.Header.Get("Accept"), "application/vnd.docker.distribution.manifest.v2+json") {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Docker-Content-Digest", digest)
	})
	mux.HandleFunc("GET /tags/list", func(w http.ResponseWriter, r *http.Request) {
		if !withTagList {
			http.NotFound(w, r)
			return
		}
		json.NewEncoder(w).Encode(map[string]any{
			"name": "cloud-tagging-10302018/gtm-cloud-image",
			"tags": []string{"4.10.0", "4.9.0", "latest", "stable"},
			"manifest": map[string]any{
				oldDigest: map[string]any{"tag": []string{"4.9.0"}, "timeUploadedMs": "1"},
				newDigest: map[string]any{"tag": []string{"4.10.0", "latest", "stable"}, "timeUploadedMs": "2"},
			},
		})
	})

	server := httptest.NewServer(mux)
	t.Cleanup(server.Close)
	useRegistry(t, server.URL)
}

func useRegistry(t *testing.T, url string) {
	t.Helper()
	before := registry
	registry = url
	t.Cleanup(func() { registry = before })
}

func TestExitCodeAndOutput(t *testing.T) {
	tests := []struct {
		name       string
		pinned     string
		noTagList  bool
		wantCode   int
		wantStdout []string
		wantStderr []string
	}{
		{name: "stable version", pinned: "4.10.0", wantCode: 0, wantStdout: []string{"4.10.0"}},
		{name: "stable digest", pinned: newDigest, wantCode: 0},
		{name: "older version names the version to pin", pinned: "4.9.0", wantCode: 1, wantStdout: []string{"4.9.0", "4.10.0", newDigest}},
		{name: "older digest", pinned: oldDigest, wantCode: 1, wantStdout: []string{"4.10.0"}},
		{name: "version name of the update is unknown", pinned: "4.9.0", noTagList: true, wantCode: 1, wantStdout: []string{newDigest}},
		{name: "unknown version", pinned: "9.9.9", wantCode: 2, wantStderr: []string{"9.9.9"}},
		{name: "stable is not a pin", pinned: "stable", wantCode: 2, wantStderr: []string{"stable"}},
		{name: "latest is not a pin", pinned: "latest", wantCode: 2, wantStderr: []string{"latest"}},
		{name: "a partial version is not a pin", pinned: "4", wantCode: 2, wantStderr: []string{"4"}},
	}
	for _, test := range tests {
		t.Run(test.name, func(t *testing.T) {
			fakeRegistry(t, !test.noTagList)
			var stdout, stderr bytes.Buffer
			if code := run([]string{test.pinned}, &stdout, &stderr); code != test.wantCode {
				t.Errorf("exit code = %d, want %d. stderr: %s", code, test.wantCode, &stderr)
			}
			for _, want := range test.wantStdout {
				if !strings.Contains(stdout.String(), want) {
					t.Errorf("stdout = %q, want it to contain %q", &stdout, want)
				}
			}
			for _, want := range test.wantStderr {
				if !strings.Contains(stderr.String(), want) {
					t.Errorf("stderr = %q, want it to contain %q", &stderr, want)
				}
			}
		})
	}
}

func TestUnreachableRegistryExits2(t *testing.T) {
	useRegistry(t, "http://127.0.0.1:1")
	var stdout, stderr bytes.Buffer
	if code := run([]string{"4.10.0"}, &stdout, &stderr); code != 2 {
		t.Errorf("exit code = %d, want 2", code)
	}
	if stdout.Len() != 0 || stderr.Len() == 0 {
		t.Errorf("stdout = %q, stderr = %q, want the error on stderr only", &stdout, &stderr)
	}
}

func TestWrongNumberOfArgumentsExits2(t *testing.T) {
	for _, args := range [][]string{{}, {"4.10.0", "4.9.0"}} {
		var stdout, stderr bytes.Buffer
		if code := run(args, &stdout, &stderr); code != 2 {
			t.Errorf("run(%q) = %d, want 2", args, code)
		}
	}
}
