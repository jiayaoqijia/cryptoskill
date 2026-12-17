// Independent benchmark Java fixture (multiline ECB, fixed IV, safe GCM).
import javax.crypto.Cipher;
import javax.crypto.spec.IvParameterSpec;

public class CryptoBridge {
    public Cipher openMultilineEcb() throws Exception {
        return Cipher.getInstance(
            "AES/ECB/PKCS7Padding"
        );
    }

    public IvParameterSpec hardcodedIv() {
        return new IvParameterSpec("IndependentIV123".getBytes());
    }

    public Cipher safeMultilineGcm() throws Exception {
        return Cipher.getInstance(
            "AES/GCM/NoPadding"
        );
    }
}
