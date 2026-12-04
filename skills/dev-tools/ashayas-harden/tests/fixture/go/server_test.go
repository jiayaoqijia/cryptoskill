package fixture

import (
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"math/big"
	"testing"
	"time"
)

func selfSigned(t *testing.T) tls.Certificate {
	k, _ := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	tpl := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "localhost"},
		NotBefore: time.Now(), NotAfter: time.Now().Add(time.Hour), DNSNames: []string{"localhost"}}
	der, err := x509.CreateCertificate(rand.Reader, tpl, tpl, &k.PublicKey, k)
	if err != nil { t.Fatal(err) }
	return tls.Certificate{Certificate: [][]byte{der}, PrivateKey: k}
}

func TestHandshake(t *testing.T) {
	ln, err := tls.Listen("tcp", "127.0.0.1:0", ServerConfig(selfSigned(t)))
	if err != nil { t.Fatal(err) }
	defer ln.Close()
	go func() { c, _ := ln.Accept(); if c != nil { c.(*tls.Conn).Handshake(); c.Close() } }()
	c, err := tls.Dial("tcp", ln.Addr().String(), &tls.Config{InsecureSkipVerify: true})
	if err != nil { t.Fatal(err) }
	defer c.Close()
	if !c.ConnectionState().HandshakeComplete { t.Fatal("no handshake") }
}
