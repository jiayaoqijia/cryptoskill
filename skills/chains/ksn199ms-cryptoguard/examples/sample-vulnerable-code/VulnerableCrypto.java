// SYNTHETIC VULNERABLE FIXTURE (Java) — DO NOT USE IN PRODUCTION.
import javax.crypto.Cipher;
import javax.crypto.spec.SecretKeySpec;
import java.security.MessageDigest;
import java.util.Random;

public class VulnerableCrypto {
    public byte[] encryptDefaultEcb(byte[] keyBytes, byte[] data) throws Exception {
        // Cipher.getInstance("AES") defaults to AES/ECB/PKCS5Padding in SunJCE
        Cipher cipher = Cipher.getInstance("AES");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(keyBytes, "AES"));
        return cipher.doFinal(data);
    }

    public byte[] encryptDes(byte[] keyBytes, byte[] data) throws Exception {
        Cipher cipher = Cipher.getInstance("DES");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(keyBytes, "DES"));
        return cipher.doFinal(data);
    }

    public byte[] weakHash(byte[] input) throws Exception {
        return MessageDigest.getInstance("MD5").digest(input);
    }

    public int weakToken() {
        return new java.util.Random().nextInt();
    }
}
