// SYNTHETIC SECURE PQC + TLS FIXTURE (Go 1.24+ stdlib crypto/mlkem and crypto/tls).
package samplesecure

import (
	"crypto/mlkem"
	"crypto/rand"
	"crypto/tls"
	"net/http"
)

func SecureTLSClient() *http.Client {
	return &http.Client{
		Transport: &http.Transport{
			TLSClientConfig: &tls.Config{
				MinVersion: tls.VersionTLS13,
				// Go 1.24+ includes X25519MLKEM768 hybrid key exchange by default in TLS 1.3
			},
		},
	}
}

func MLKEM768RoundTrip() ([]byte, []byte, error) {
	dk, err := mlkem.GenerateKey768()
	if err != nil {
		return nil, nil, err
	}
	ek := dk.EncapsulationKey()
	sharedEncap, ciphertext := ek.Encapsulate()
	sharedDecap, err := dk.Decapsulate(ciphertext)
	if err != nil {
		return nil, nil, err
	}
	_ = ciphertext
	return sharedEncap, sharedDecap, nil
}

func SecureRandomBytes(n int) ([]byte, error) {
	buf := make([]byte, n)
	_, err := rand.Read(buf)
	return buf, err
}
