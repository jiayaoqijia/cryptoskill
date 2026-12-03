depth=2 C=US, O=Google Trust Services LLC, CN=GTS Root R4
verify return:1
depth=1 C=US, O=Google Trust Services, CN=WE2
verify return:1
depth=0 CN=smtp.gmail.com
verify return:1
CONNECTED(00000005)
---
Certificate chain
 0 s:CN=smtp.gmail.com
   i:C=US, O=Google Trust Services, CN=WE2
   a:PKEY: EC, (prime256v1); sigalg: ecdsa-with-SHA256
   v:NotBefore: Nov  3 08:28:36 2026 GMT; NotAfter: Jan 26 08:28:35 2027 GMT
 1 s:C=US, O=Google Trust Services, CN=WE2
   i:C=US, O=Google Trust Services LLC, CN=GTS Root R4
   a:PKEY: EC, (prime256v1); sigalg: ecdsa-with-SHA384
   v:NotBefore: Dec 13 09:00:00 2023 GMT; NotAfter: Feb 20 14:00:00 2029 GMT
 2 s:C=US, O=Google Trust Services LLC, CN=GTS Root R4
   i:C=BE, O=GlobalSign nv-sa, OU=Root CA, CN=GlobalSign Root CA
   a:PKEY: EC, (secp384r1); sigalg: sha256WithRSAEncryption
   v:NotBefore: Nov 15 03:43:21 2023 GMT; NotAfter: Jan 28 00:00:42 2028 GMT
---
Server certificate
-----BEGIN CERTIFICATE-----
MIIDejCCAyGgAwIBAgIRANdTd5e1qr5rCXq8PLTzA8IwCgYIKoZIzj0EAwIwOzEL
MAkGA1UEBhMCVVMxHjAcBgNVBAoTFUdvb2dsZSBUcnVzdCBTZXJ2aWNlczEMMAoG
A1UEAxMDV0UyMB4XDTI2MTEwMzA4MjgzNloXDTI3MDEyNjA4MjgzNVowGTEXMBUG
A1UEAxMOc210cC5nbWFpbC5jb20wWTATBgcqhkjOPQIBBggqhkjOPQMBBwNCAAQV
efM5ZR2MRy71ZVZ3Vedoh3+jGMpDX/WHsT8tUQJtriP8WSdGWXPpzFXnzY7tJlMy
eZJO6WTX9/DN0r0cpJVPo4ICJjCCAiIwDgYDVR0PAQH/BAQDAgeAMBMGA1UdJQQM
MAoGCCsGAQUFBwMBMAwGA1UdEwEB/wQCMAAwHQYDVR0OBBYEFEvFmZqwl3sisBUN
F0cXRv5t87MCMB8GA1UdIwQYMBaAFHW+xHeuifZEN33PsWgfHRrr3DRZMDUGCCsG
AQUFBwEBBCkwJzAlBggrBgEFBQcwAoYZaHR0cDovL2kucGtpLmdvb2cvd2UyLmNy
dDAZBgNVHREEEjAQgg5zbXRwLmdtYWlsLmNvbTATBgNVHSAEDDAKMAgGBmeBDAEC
ATA2BgNVHR8ELzAtMCugKaAnhiVodHRwOi8vYy5wa2kuZ29vZy93ZTIvR3QwR2w2
UW9HQVUuY3JsMIIBDAYKKwYBBAHWeQIEAgSB/QSB+gD4AHUA1tWNqdAXU/NqSqDH
V0kCr+vH3CzTjNn3ZMgMiRkenwIAAAGhoL04VAAABAMARjBEAiAGVw6jKR29bYO0
EGo6x0fGKHZvsMd+cGHJHdbDA9lp8QIgYEGxnjuQWLYz8ZEjIv2a3SuKdC11v65j
pHtcAwnWBIgAfwCigQAYc04Xbh1H4JVA84G6VGaXzWOoQ1BxbrgJTtrxDQAAAaGg
vTh2AAgAAAUANkrHtgQDAEgwRgIhAIUUU1zaL7Uh4mZPNjPnTDIp/mNp7g6XrPJ/
LnxNxCvvAiEAqysvytWfiNZ57Qbpe/iGroTXyK377ypXWQSlqCJILsUwCgYIKoZI
zj0EAwIDRwAwRAIgVq2DG4khdM9pd8rcXNWR6oomcEMa/wFvm0T1ftQUV9sCIERV
LL+2vpVa3rVYSe89FwwuxjPcgTc3JvCNO0LRJV8f
-----END CERTIFICATE-----
subject=CN=smtp.gmail.com
issuer=C=US, O=Google Trust Services, CN=WE2
---
No client certificate CA names sent
Requested Signature Algorithms: ecdsa_secp256r1_sha256:rsa_pss_rsae_sha256:rsa_pkcs1_sha256:ecdsa_secp384r1_sha384:rsa_pss_rsae_sha384:rsa_pkcs1_sha384:rsa_pss_rsae_sha512:rsa_pkcs1_sha512:rsa_pkcs1_sha1
Shared Requested Signature Algorithms: ecdsa_secp256r1_sha256:rsa_pss_rsae_sha256:rsa_pkcs1_sha256:ecdsa_secp384r1_sha384:rsa_pss_rsae_sha384:rsa_pkcs1_sha384:rsa_pss_rsae_sha512:rsa_pkcs1_sha512
Peer signing digest: SHA256
Peer signature type: ecdsa_secp256r1_sha256
Negotiated TLS1.3 group: X25519MLKEM768
---
SSL handshake has read 4210 bytes and written 1666 bytes
Verification: OK
Verified peername: smtp.gmail.com
---
New, TLSv1.3, Cipher is TLS_AES_256_GCM_SHA384
Protocol: TLSv1.3
Server public key is 256 bit
This TLS version forbids renegotiation.
Compression: NONE
Expansion: NONE
No ALPN negotiated
Early data was not sent
Verify return code: 0 (ok)
---
ECH: NOT CONFIGURED: -103
---
250 LIMITS MAILMAX=1000 RCPTMAX=100
DONE
