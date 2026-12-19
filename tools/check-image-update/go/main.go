// Command check-image-update tells you when Google has released a newer sGTM image than the one you pinned.
//
// It compares the version or digest you pinned with the digest behind the :stable tag.
// It only reads from the registry. It never deploys anything.
//
// Exit codes: 0 = up to date, 1 = update available, 2 = the check failed.
//
// Starting point, not actively maintained. Last checked on 2026-12-19 with Go 1.27.
package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"regexp"
	"strings"
	"time"
)

// Google's guide names the image and its :stable tag:
// https://developers.google.com/tag-platform/tag-manager/server-side/manual-setup-guide#view_all_available_settings_for_the_docker_image
var registry = "https://gcr.io/v2/cloud-tagging-10302018/gtm-cloud-image"

// Accept every type of manifest, so that the digest is the one Docker shows.
// https://github.com/opencontainers/distribution-spec/blob/main/spec.md#pulling-manifests
var manifestTypes = strings.Join([]string{
	"application/vnd.oci.image.index.v1+json",
	"application/vnd.oci.image.manifest.v1+json",
	"application/vnd.docker.distribution.manifest.list.v2+json",
	"application/vnd.docker.distribution.manifest.v2+json",
}, ", ")

var (
	versionPattern = regexp.MustCompile(`^\d+\.\d+\.\d+$`)
	digestPattern  = regexp.MustCompile(`^sha256:[0-9a-f]{64}$`)
	client         = &http.Client{Timeout: 30 * time.Second}
)

func call(method, path, accept string) (*http.Response, error) {
	request, err := http.NewRequest(method, registry+path, nil)
	if err != nil {
		return nil, err
	}
	if accept != "" {
		request.Header.Set("Accept", accept)
	}
	return client.Do(request)
}

// getDigest returns the digest that a tag points to.
func getDigest(tag string) (string, error) {
	response, err := call(http.MethodHead, "/manifests/"+tag, manifestTypes)
	if err != nil {
		return "", err
	}
	defer response.Body.Close()

	digest := response.Header.Get("Docker-Content-Digest")
	switch {
	case response.StatusCode == http.StatusNotFound:
		return "", fmt.Errorf("%s is not in the registry", tag)
	case response.StatusCode != http.StatusOK:
		return "", errors.New(response.Status)
	case digest == "":
		return "", fmt.Errorf("the registry returned no digest for %s", tag)
	}
	return digest, nil
}

// getVersion returns the version of a digest, or the digest if the version is unknown.
// The version is only a help for the reader. An error must not hide the update.
func getVersion(digest string) string {
	response, err := call(http.MethodGet, "/tags/list", "")
	if err != nil {
		return digest
	}
	defer response.Body.Close()

	// Google's registry adds "manifest" to the standard response.
	var list struct {
		Manifest map[string]struct {
			Tag []string `json:"tag"`
		} `json:"manifest"`
	}
	if err := json.NewDecoder(response.Body).Decode(&list); err != nil {
		return digest
	}
	for _, tag := range list.Manifest[digest].Tag {
		if versionPattern.MatchString(tag) {
			return tag
		}
	}
	return digest
}

// compare returns the digests of the pinned image and of the stable image.
func compare(pinned string) (pinnedDigest, stableDigest string, err error) {
	switch {
	case digestPattern.MatchString(pinned):
		pinnedDigest = pinned
	case versionPattern.MatchString(pinned):
		if pinnedDigest, err = getDigest(pinned); err != nil {
			return "", "", err
		}
	default:
		return "", "", fmt.Errorf("%s is not a version such as 4.10.0, or a digest", pinned)
	}
	stableDigest, err = getDigest("stable")
	return pinnedDigest, stableDigest, err
}

func run(arguments []string, stdout, stderr io.Writer) int {
	if len(arguments) != 1 || strings.HasPrefix(arguments[0], "-") {
		fmt.Fprintln(stderr, "usage: check-image-update VERSION_OR_DIGEST")
		return 2
	}
	pinned := arguments[0]

	pinnedDigest, stableDigest, err := compare(pinned)
	if err != nil {
		fmt.Fprintf(stderr, "Check failed: %v\n", err)
		return 2
	}

	if pinnedDigest == stableDigest {
		fmt.Fprintf(stdout, "Up to date: %s is the stable version.\n", pinned)
		return 0
	}

	fmt.Fprintf(stdout, "Update available: %s is pinned, stable is %s.\n", pinned, getVersion(stableDigest))
	fmt.Fprintf(stdout, "Stable digest: %s\n", stableDigest)
	return 1
}

func main() {
	os.Exit(run(os.Args[1:], os.Stdout, os.Stderr))
}
