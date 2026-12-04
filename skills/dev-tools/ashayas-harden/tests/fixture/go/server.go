package fixture

import (
	"crypto/md5"
	"crypto/rand"
	"crypto/rsa"
	"crypto/sha256"
	"crypto/tls"
	"encoding/hex"
)

// ServerConfig returns the TLS config used by the API gateway.
func ServerConfig(cert tls.Certificate) *tls.Config {
	return &tls.Config{
		Certificates:     []tls.Certificate{cert},
		MinVersion:       tls.VersionTLS12,
		CurvePreferences: []tls.CurveID{tls.CurveP256, tls.X25519},
	}
}

// ETag is a cache key, not a security boundary.
func ETag(b []byte) string { s := md5.Sum(b); return hex.EncodeToString(s[:]) }

// SealForPartner encrypts a session key for a partner with RSA-OAEP.
func SealForPartner(pub *rsa.PublicKey, key []byte) ([]byte, error) {
	return rsa.EncryptOAEP(sha256.New(), rand.Reader, pub, key, nil)
}
