depth=0 CN=*.badssl.com
verify error:num=20:unable to get local issuer certificate
verify return:1
depth=0 CN=*.badssl.com
verify error:num=21:unable to verify the first certificate
verify return:1
depth=0 CN=*.badssl.com
verify return:1
CONNECTED(00000005)
---
Certificate chain
 0 s:CN=*.badssl.com
   i:C=US, O=Let's Encrypt, CN=YR2
   a:PKEY: RSA, 2048 (bit); sigalg: sha256WithRSAEncryption
   v:NotBefore: Dec  1 20:02:53 2026 GMT; NotAfter: Mar  1 20:02:52 2027 GMT
---
Server certificate
-----BEGIN CERTIFICATE-----
MIIFCzCCA/OgAwIBAgISBetfJ3xYtglUOJwIHl5XqjT6MA0GCSqGSIb3DQEBCwUA
MDMxCzAJBgNVBAYTAlVTMRYwFAYDVQQKEw1MZXQncyBFbmNyeXB0MQwwCgYDVQQD
EwNZUjIwHhcNMjYxMjAxMjAwMjUzWhcNMjcwMzAxMjAwMjUyWjAXMRUwEwYDVQQD
DAwqLmJhZHNzbC5jb20wggEiMA0GCSqGSIb3DQEBAQUAA4IBDwAwggEKAoIBAQC5
0FzevsCwcDQk7WBMVCNK6uZtmOOrA9G8Zed4Nr0lsnmwQAmtnsWjNYbBWW8J3ANL
Rehcc7bYLXnpwzNVyfnk0Gw1vgaUCF9ztFt/ToWcpkp2+klEmUJogdXMJrWfuhCI
jm5gLG0OhAdPZfTgZmjbMbljAxYMXROs01JxcX6sDWiDswBoQoHyjHzj01m8NbDR
EYFPdJr/fDXOe0mUeDX+Dv00sSOoHOrQN66cD92dQEm7cp3tmdJk1EfIr8QF1j6u
PdXTfwCgVTVPuSxcsieKOckgG0bbUdTc7qwLDlHKHQ2lm4Evd8ekIive0WWjZf6m
IE/xP1u22gJiGoybUFjfAgMBAAGjggIzMIICLzAOBgNVHQ8BAf8EBAMCBaAwEwYD
VR0lBAwwCgYIKwYBBQUHAwEwDAYDVR0TAQH/BAIwADAdBgNVHQ4EFgQUnW8Inp6A
B5+zTG3XyAKpagb0u4owHwYDVR0jBBgwFoAUQBUtJnntMiCe35pyHdYyH4EMgQww
MwYIKwYBBQUHAQEEJzAlMCMGCCsGAQUFBzAChhdodHRwOi8veXIyLmkubGVuY3Iu
b3JnLzAjBgNVHREEHDAaggwqLmJhZHNzbC5jb22CCmJhZHNzbC5jb20wEwYDVR0g
BAwwCjAIBgZngQwBAgEwLwYDVR0fBCgwJjAkoCKgIIYeaHR0cDovL3lyMi5jLmxl
bmNyLm9yZy8xMjMuY3JsMIIBGAYKKwYBBAHWeQIEAgSCAQgEggEEAQIAfwBZbmwz
hpSyWXKiVsig6N2QSnboCD3ahzsBCDgoFDzuWQAAAaIzaYiZAAgAAAUANyPsSwQD
AEgwRgIhAMqc/zvkX9gowvQ1SL+osvQZu+6dvucmnTUuEnT6lRLtAiEAi49xPzBL
1OcLcq18HkZr24Jq5U1CvHlYmjUbQWQHNuMAfwCigQAYc04Xbh1H4JVA84G6VGaX
zWOoQ1BxbrgJTtrxDQAAAaIzaYrjAAgAAAUAWwJ5pgQDAEgwRgIhAPi1WRpc8Njk
W6VK1e4JhWWLyC97pxp3E6XpH2shvsU2AiEAxNfoXGHWGoCiUPwDd+3fJX1WgbG1
YVQI7sUdFAP4a1swDQYJKoZIhvcNAQELBQADggEBAD3dsWYVyYxjZ+bu92jDMVgh
lHcvnI9ULgmXt9v+b4v3W++X0zvE6fbmedfhHIMkqyRJzFd0hkL/AtnwPhSE58JG
E7mAqfUnc+4bc1Uzj+ATtTUeN4bOZS5XjJjgAiic3fG79RwShQJbBZc69gHWPgUI
qao2ITsbbby7By8DpD0pIV+V2xtjwjQztlfjDKZRNlZjBPHoSxAgZxjzVaXzRjLe
1fHtm78ngfg9L2iUOSfd0OmKZi/txuNU/W7XOTCDGxyJM2UHv9E50k+VV8ycGcyW
7gyGXtGZ3gnNBGRMKa1isY0dzbBwHDVKilAL9TogeI+DyR0foJ7m1ov23g0h15s=
-----END CERTIFICATE-----
subject=CN=*.badssl.com
issuer=C=US, O=Let's Encrypt, CN=YR2
---
No client certificate CA names sent
Peer signing digest: SHA512
Peer signature type: rsa_pkcs1_sha512
Peer Temp Key: DH, 2048 bits
---
SSL handshake has read 2443 bytes and written 1854 bytes
Verification error: unable to verify the first certificate
---
New, TLSv1.2, Cipher is DHE-RSA-AES128-GCM-SHA256
Protocol: TLSv1.2
Server public key is 2048 bit
Secure Renegotiation IS supported
Compression: NONE
Expansion: NONE
No ALPN negotiated
SSL-Session:
    Protocol  : TLSv1.2
    Cipher    : DHE-RSA-AES128-GCM-SHA256
    Session-ID: EFD6644537B8DA7830C5BACA7B4079505C477D5716E87E89AB91D5055BA2C9A4
    Session-ID-ctx: 
    Master-Key: 71858767EBC888904B766FDEDBF667F494CB63C32D33F82BFA9BDAE2D9C7A161E5D590BA9493992B554D128973D0DD10
    PSK identity: None
    PSK identity hint: None
    SRP username: None
    TLS session ticket lifetime hint: 300 (seconds)
    TLS session ticket:

    Start Time: 1796300429
    Timeout   : 7200 (sec)
    Verify return code: 21 (unable to verify the first certificate)
    Extended master secret: no
---
ECH: NOT CONFIGURED: -103
---
DONE
