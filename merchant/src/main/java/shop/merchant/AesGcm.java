package shop.merchant;

import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.Key;
import java.security.Provider;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;

/** AES-GCM。輸出是 12 位元組的隨機 IV 加上密文與驗證碼。 */
final class AesGcm {
    private static final int IV_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private AesGcm() {
    }

    static byte[] encrypt(Provider provider, Key key, byte[] plain, String aad) {
        byte[] iv = new byte[IV_BYTES];
        RANDOM.nextBytes(iv);
        byte[] sealed = run(provider, Cipher.ENCRYPT_MODE, key, iv, plain, aad);
        byte[] out = Arrays.copyOf(iv, IV_BYTES + sealed.length);
        System.arraycopy(sealed, 0, out, IV_BYTES, sealed.length);
        return out;
    }

    static byte[] decrypt(Provider provider, Key key, byte[] data, String aad) {
        return run(provider, Cipher.DECRYPT_MODE, key, Arrays.copyOf(data, IV_BYTES),
                Arrays.copyOfRange(data, IV_BYTES, data.length), aad);
    }

    private static byte[] run(Provider provider, int mode, Key key, byte[] iv, byte[] input, String aad) {
        try {
            var cipher = Cipher.getInstance("AES/GCM/NoPadding", provider);
            cipher.init(mode, key, new GCMParameterSpec(TAG_BITS, iv));
            cipher.updateAAD(aad.getBytes(StandardCharsets.UTF_8));
            return cipher.doFinal(input);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException("加解密失敗", e);
        }
    }
}
