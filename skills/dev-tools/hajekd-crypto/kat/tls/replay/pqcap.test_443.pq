depth=2 C=US, O=Google Trust Services LLC, CN=GTS Root R4
verify return:1
depth=1 C=US, O=Google Trust Services, CN=WE1
verify return:1
depth=0 CN=api.anthropic.com
verify return:1
CONNECTED(00000005)
---
Certificate chain
 0 s:CN=api.anthropic.com
   i:C=US, O=Google Trust Services, CN=WE1
   a:PKEY: EC, (prime256v1); sigalg: ecdsa-with-SHA256
   v:NotBefore: Nov 19 18:50:10 2026 GMT; NotAfter: Feb 17 19:49:15 2027 GMT
 1 s:C=US, O=Google Trust Services, CN=WE1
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
MIIDgTCCAyegAwIBAgIRAJMcegQNQCglEzojpukRje8wCgYIKoZIzj0EAwIwOzEL
MAkGA1UEBhMCVVMxHjAcBgNVBAoTFUdvb2dsZSBUcnVzdCBTZXJ2aWNlczEMMAoG
A1UEAxMDV0UxMB4XDTI2MTExOTE4NTAxMFoXDTI3MDIxNzE5NDkxNVowHDEaMBgG
A1UEAxMRYXBpLmFudGhyb3BpYy5jb20wWTATBgcqhkjOPQIBBggqhkjOPQMBBwNC
AATfTM7DurzAqdEZoYm+9f291SXzVdfXfmoO6GsWcd1z5e6w7J0toTSTpQdTjj+J
GLI7m3yFHBtwicWQZJODojXCo4ICKTCCAiUwDgYDVR0PAQH/BAQDAgeAMBMGA1Ud
JQQMMAoGCCsGAQUFBwMBMAwGA1UdEwEB/wQCMAAwHQYDVR0OBBYEFMsvYluY5cpv
2kgJ8Dw3VeQGRTE0MB8GA1UdIwQYMBaAFJB3kjVnxP+ozKnme9mAeXvMk/k4MDUG
CCsGAQUFBwEBBCkwJzAlBggrBgEFBQcwAoYZaHR0cDovL2kucGtpLmdvb2cvd2Ux
LmNydDAcBgNVHREEFTATghFhcGkuYW50aHJvcGljLmNvbTATBgNVHSAEDDAKMAgG
BmeBDAECATA2BgNVHR8ELzAtMCugKaAnhiVodHRwOi8vYy5wa2kuZ29vZy93ZTEv
alk3dzdQSTA0NkEuY3JsMIIBDAYKKwYBBAHWeQIEAgSB/QSB+gD4AH8AWW5sM4aU
sllyolbIoOjdkEp26Ag92oc7AQg4KBQ87lkAAAGh9VwE0gAIAAAFACpncOkEAwBI
MEYCIQC4WfYLo5P+TBF6+s5F9p2K0bD8N6faJaNeYFvfZ2E+IAIhANTq9h/Js2nb
KLNaoDvLLbbvtZTg7wqXRPFRXNLqbYBmAHUAABpdGhwtk3W2SFV4+C9xoa5u7zl9
KXyK4xV7yt7hoB4AAAGh9VwGlgAABAMARjBEAiAmrxCubiUcnVzhnSml6bcds8e2
OZrOCYIOO5lPsOXKAwIgd7/9tainnhZJbcmfThAW5NRa4aZLt0pltCEMbRQcBRow
CgYIKoZIzj0EAwIDSAAwRQIhAI5BO0SgJWvZL6bzHIMthRsW/WPHJDyog4Tie9iK
JkkWAiAiqkToAPBbYj2qDrVo9bHKiBBgUK+kZAnEFyLnkx0DHw==
-----END CERTIFICATE-----
subject=CN=api.anthropic.com
issuer=C=US, O=Google Trust Services, CN=WE1
---
No client certificate CA names sent
Peer signing digest: SHA256
Peer signature type: ecdsa_secp256r1_sha256
Negotiated TLS1.3 group: X25519MLKEM768
---
SSL handshake has read 3877 bytes and written 1606 bytes
Verification: OK
Verified peername: api.anthropic.com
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
DONE
