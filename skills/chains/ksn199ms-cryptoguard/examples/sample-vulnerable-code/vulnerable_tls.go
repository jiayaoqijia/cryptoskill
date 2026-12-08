// SYNTHETIC VULNERABLE FIXTURE (Go) — DO NOT USE IN PRODUCTION.
package samplevulnerable

import (
	"crypto/des"
	"crypto/md5"
	"crypto/tls"
	"math/rand"
	"net/http"
)

func InsecureHTTPClient() *http.Client {
	return &http.Client{
		Transport: &http.Transport{
			TLSClientConfig: &tls.Config{
				InsecureSkipVerify: true,
				MinVersion:         tls.VersionTLS10,
			},
		},
	}
}

func WeakHash(data []byte) [16]byte {
	return md5.Sum(data)
}

func WeakCipher(key []byte) error {
	_, err := des.NewCipher(key)
	return err
}

func WeakSessionNumber() int {
	return rand.Int()
}
