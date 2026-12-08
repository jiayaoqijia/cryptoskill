/* SYNTHETIC SECURE OPENSSL 3.5+ PQC NOTE (C) — ML-KEM-768 / ML-DSA-65 EVP API outline. */
#include <openssl/evp.h>
#include <openssl/rand.h>

int generate_csprng_key(unsigned char *out, int len) {
    return RAND_bytes(out, len); /* Returns 1 on success */
}

/* On OpenSSL 3.5.0+, native PQC EVP keys can be generated via EVP_PKEY_Q_keygen:
 *   EVP_PKEY *kem = EVP_PKEY_Q_keygen(NULL, NULL, "ML-KEM-768");
 *   EVP_PKEY *sig = EVP_PKEY_Q_keygen(NULL, NULL, "ML-DSA-65");
 */
