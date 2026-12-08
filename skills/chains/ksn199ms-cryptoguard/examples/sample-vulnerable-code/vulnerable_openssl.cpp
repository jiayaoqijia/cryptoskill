// SYNTHETIC VULNERABLE FIXTURE (C++) — DO NOT USE IN PRODUCTION.
#include <cstdlib>
#include <random>
#include <openssl/evp.h>
#include <openssl/ssl.h>

void insecure_cpp_cipher(EVP_CIPHER_CTX* ctx, const unsigned char* key) {
    EVP_EncryptInit_ex(ctx, EVP_aes_256_ecb(), nullptr, key, nullptr);
}

void disable_cpp_verify(SSL_CTX* ctx) {
    SSL_CTX_set_verify(ctx, SSL_VERIFY_NONE, nullptr);
}

unsigned int insecure_cpp_rng() {
    return std::rand();
}
