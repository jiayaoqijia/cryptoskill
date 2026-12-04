import javax.crypto.Cipher;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;

class Crypto {
    static byte[] fingerprint(byte[] b) throws Exception { return MessageDigest.getInstance("SHA-1").digest(b); }
    static Cipher legacy() throws Exception { return Cipher.getInstance("AES/ECB/PKCS5Padding"); }
    static Cipher modern() throws Exception { return Cipher.getInstance("AES/GCM/NoPadding"); }
    static KeyPairGenerator kpg() throws Exception { return KeyPairGenerator.getInstance("EC"); }
}
