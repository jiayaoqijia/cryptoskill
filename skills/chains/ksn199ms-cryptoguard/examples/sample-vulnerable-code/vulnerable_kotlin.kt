// SYNTHETIC VULNERABLE FIXTURE (Kotlin) — DO NOT USE IN PRODUCTION.
import java.security.KeyPairGenerator
import javax.crypto.Cipher
import javax.crypto.spec.IvParameterSpec

val JWT_SECRET = "synthetic-kotlin-jwt-secret-value"

fun encryptKotlinEcb(data: ByteArray): ByteArray {
    val cipher = Cipher.getInstance("AES/ECB/PKCS5Padding")
    return cipher.doFinal(data)
}

fun fixedKotlinIv(): IvParameterSpec {
    return IvParameterSpec("static-iv-123456".toByteArray())
}

fun weakKotlinRsa() {
    val kpg = KeyPairGenerator.getInstance("RSA")
    kpg.initialize(1024)
}

fun unsignedJwtParse(parser: Any, token: String) {
    // Pattern for JJWT unsigned JWT parsing
    Jwts.parserBuilder().build().parseClaimsJwt(token)
}
