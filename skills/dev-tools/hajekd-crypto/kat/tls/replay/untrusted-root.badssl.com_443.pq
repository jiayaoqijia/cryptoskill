depth=1 C=US, ST=California, L=San Francisco, O=BadSSL, CN=BadSSL Untrusted Root Certificate Authority
verify error:num=19:self-signed certificate in certificate chain
verify return:1
depth=1 C=US, ST=California, L=San Francisco, O=BadSSL, CN=BadSSL Untrusted Root Certificate Authority
verify return:1
depth=0 C=US, ST=California, L=San Francisco, O=BadSSL, CN=*.badssl.com
verify return:1
CONNECTED(00000005)
---
Certificate chain
 0 s:C=US, ST=California, L=San Francisco, O=BadSSL, CN=*.badssl.com
   i:C=US, ST=California, L=San Francisco, O=BadSSL, CN=BadSSL Untrusted Root Certificate Authority
   a:PKEY: RSA, 2048 (bit); sigalg: sha256WithRSAEncryption
   v:NotBefore: Dec  1 21:01:41 2026 GMT; NotAfter: Nov 30 21:01:41 2028 GMT
 1 s:C=US, ST=California, L=San Francisco, O=BadSSL, CN=BadSSL Untrusted Root Certificate Authority
   i:C=US, ST=California, L=San Francisco, O=BadSSL, CN=BadSSL Untrusted Root Certificate Authority
   a:PKEY: RSA, 4096 (bit); sigalg: sha256WithRSAEncryption
   v:NotBefore: Jul  7 06:31:35 2016 GMT; NotAfter: Jul  2 06:31:35 2036 GMT
---
Server certificate
-----BEGIN CERTIFICATE-----
MIIEmTCCAoGgAwIBAgIJAIgaHD2X52beMA0GCSqGSIb3DQEBCwUAMIGBMQswCQYD
VQQGEwJVUzETMBEGA1UECAwKQ2FsaWZvcm5pYTEWMBQGA1UEBwwNU2FuIEZyYW5j
aXNjbzEPMA0GA1UECgwGQmFkU1NMMTQwMgYDVQQDDCtCYWRTU0wgVW50cnVzdGVk
IFJvb3QgQ2VydGlmaWNhdGUgQXV0aG9yaXR5MB4XDTI2MTIwMTIxMDE0MVoXDTI4
MTEzMDIxMDE0MVowYjELMAkGA1UEBhMCVVMxEzARBgNVBAgMCkNhbGlmb3JuaWEx
FjAUBgNVBAcMDVNhbiBGcmFuY2lzY28xDzANBgNVBAoMBkJhZFNTTDEVMBMGA1UE
AwwMKi5iYWRzc2wuY29tMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA
wgTs+IzuBMKz2FDVcFjMkxjrXKhoSbAitfmVnrErLHY+bMBLYExM6rK0wA+AtrD5
csmGAvlcQV0TK39xxEu86ZQuUDemZxxhjPZBQsVG0xaHJ5906wqdEVImIXNshEx5
VeTRa+gGPUgVUq2zKNuq/27/YJVKd2s58STRMbbdTcDE/FO5bUKttXz+rvUV0jNI
5yJxx8IUemwo6jdK3+pstXK0flqiFtxpsVdE2woSq97DD0d0XEEi4Zr5G5PmrSIG
KS6xukkcDCeeo/uL90ByAKySCNmMV4RTgQXL5v5rVJhAJ4XHELtzcO9pGEEHRVV8
+WQ/PSzDqXzrkxpMhtHKhQIDAQABozIwMDAJBgNVHRMEAjAAMCMGA1UdEQQcMBqC
DCouYmFkc3NsLmNvbYIKYmFkc3NsLmNvbTANBgkqhkiG9w0BAQsFAAOCAgEAjP10
wsNMu2PXPRnDHf58XrEKRf8C6P5dU12cy4xnNPnjl72CDZEwlufYAi2e7AdvwQ7P
gIyttTQXhiOb2BFnUV7/3iJxWvi/CZ01Nhmr6OgDn2XLxbdGb8ebU566jOACkRxP
z/ODzIm6O6cLP+TnGr1Hd8uCSDcr6H16joTAEeXMVJgG24RISIfRdQPHU2y65Hyf
gVjLNmnQs36b13krdUg7LZk/qIu9hwvuym0RfrSi1piIt3SXAUhNnJrtnbuwMkFA
A8aeWILKn8v3UnIJEdgXFmKvScQ4E5j7RxCx42x+hv1Jo6D1epkt3phNGHrEQzbf
mf8wMUKYUb9AzBiL8cSTb6KfLWg+Addj/R3uHsk1JzgET5boBnF0Ky40VXEX6ZhH
L6rD2c2o+W16DAfKceb4ysFxX8Cl7YFgMF7tcBvX6Wa5yFeLokXDpFM5vWM98iaP
EAifx8zFwYmfPuN+LYT1niNX4tmTmXXu1CmO5o6pRsXIwtRcFODWpIfcVOZ3wBWC
R1NU5XH0KjGLEzbggxYrtVZUO1siFnIZHKzN8Fx6xZm7sVfFI8/uYqHNDKIxfqTt
eyo9Bmuei42gaMz9ztvujBZ/Z8dUmeR/q8/YMiSEMIvCFpowZM2yGxgvIiFmiGZ/
nBMaNO1UB8x9sBbPpPq1tJTpyi7/jR+PVjc7ti0=
-----END CERTIFICATE-----
subject=C=US, ST=California, L=San Francisco, O=BadSSL, CN=*.badssl.com
issuer=C=US, ST=California, L=San Francisco, O=BadSSL, CN=BadSSL Untrusted Root Certificate Authority
---
No client certificate CA names sent
Peer signing digest: SHA512
Peer signature type: rsa_pkcs1_sha512
Peer Temp Key: DH, 2048 bits
---
SSL handshake has read 3998 bytes and written 1852 bytes
Verification error: self-signed certificate in certificate chain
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
    Session-ID: 5EB2A59E9ACBBFAB3081BC5F310A6EEE0037CD3A50DAD5773A43E98C209F6E71
    Session-ID-ctx: 
    Master-Key: 4C605FF63703CD65E4A6EE680477648A200F394C129A9D3485B24C938A2091FB2878553F2E57CCC6EDC24DAF3F0D4C14
    PSK identity: None
    PSK identity hint: None
    SRP username: None
    TLS session ticket lifetime hint: 300 (seconds)
    TLS session ticket:

    Start Time: 1796300449
    Timeout   : 7200 (sec)
    Verify return code: 19 (self-signed certificate in certificate chain)
    Extended master secret: no
---
ECH: NOT CONFIGURED: -103
---
DONE
