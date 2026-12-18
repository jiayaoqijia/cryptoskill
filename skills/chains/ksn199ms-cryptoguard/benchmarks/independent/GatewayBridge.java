// Independent Java benchmark (unqualified Random, multiline ECB, safe GCM)
import java.util.Random;
import javax.crypto.Cipher;

public class GatewayBridge {
    public Cipher weakCipher() throws Exception {
        return Cipher.getInstance(
            "AES/ECB/PKCS5Padding"
        );
    }

    public int weakSessionSeed() {
        return new Random().nextInt();
    }

    public Cipher safeCipher() throws Exception {
        return Cipher.getInstance("AES/GCM/NoPadding");
    }
}
