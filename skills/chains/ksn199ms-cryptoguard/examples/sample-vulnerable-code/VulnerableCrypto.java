// SYNTHETIC VULNERABLE FIXTURE (Java) — DO NOT USE IN PRODUCTION.
import javax.crypto.Cipher;
import javax.crypto.spec.IvParameterSpec;
import javax.crypto.spec.SecretKeySpec;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.util.Random;

public class VulnerableCrypto {
    public byte[] encryptDefaultEcb(byte[] keyBytes, byte[] data) throws Exception {
        Cipher cipher = Cipher.getInstance("AES");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(keyBytes, "AES"));
        return cipher.doFinal(data);
    }

    public byte[] encryptExplicitEcbPkcs5(byte[] keyBytes, byte[] data) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/ECB/PKCS5Padding");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(keyBytes, "AES"));
        return cipher.doFinal(data);
    }

    public byte[] encryptExplicitEcbNoPadding(byte[] keyBytes, byte[] data) throws Exception {
        Cipher cipher = Cipher.getInstance("AES/ECB/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(keyBytes, "AES"));
        return cipher.doFinal(data);
    }

    public byte[] encryptDes(byte[] keyBytes, byte[] data) throws Exception {
        Cipher cipher = Cipher.getInstance("DES");
        cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(keyBytes, "DES"));
        return cipher.doFinal(data);
    }

    public IvParameterSpec fixedIv() {
        return new IvParameterSpec("1234567890123456".getBytes());
    }

    public void weakRsaKey() throws Exception {
        KeyPairGenerator kpg = KeyPairGenerator.getInstance("RSA");
        kpg.initialize(1024);
    }

    public byte[] weakHash(byte[] input) throws Exception {
        return MessageDigest.getInstance("MD5").digest(input);
    }

    public int weakToken() {
        return new java.util.Random().nextInt();
    }
}
