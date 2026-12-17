// SYNTHETIC SECURE FIXTURE (Kotlin) — Safe AES/GCM/NoPadding and SecureRandom.
import java.security.KeyPairGenerator
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec

fun encryptKotlinGcm(keyBytes: ByteArray, plaintext: ByteArray): Pair<ByteArray, ByteArray> {
    val iv = ByteArray(12).also { SecureRandom().nextBytes(it) }
    val cipher = Cipher.getInstance("AES/GCM/NoPadding")
    cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(keyBytes, "AES"), GCMParameterSpec(128, iv))
    return iv to cipher.doFinal(plaintext)
}

fun strongKotlinRsa() {
    val kpg = KeyPairGenerator.getInstance("RSA")
    kpg.initialize(3072)
}
