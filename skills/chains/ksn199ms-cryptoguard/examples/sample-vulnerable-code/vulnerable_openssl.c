/* SYNTHETIC VULNERABLE FIXTURE (C) — DO NOT USE IN PRODUCTION. */
#include <stdlib.h>
#include <openssl/evp.h>
#include <openssl/ssl.h>

void insecure_encrypt_ecb(EVP_CIPHER_CTX *ctx, const unsigned char *key) {
    EVP_EncryptInit_ex(ctx, EVP_aes_128_ecb(), NULL, key, NULL);
}

void disable_tls_verification(SSL_CTX *ctx) {
    SSL_CTX_set_verify(ctx, SSL_VERIFY_NONE, NULL);
}

int insecure_session_id(void) {
    return rand();
}
