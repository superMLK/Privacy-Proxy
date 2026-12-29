package shop.merchant;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.security.Security;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;
import shop.merchant.PiiCodec.Stored;

class EncryptedPiiCodecTest {
    private final PiiCodec codec = new EncryptedPiiCodec(new SoftwareKeyWrapper());
    private final Pii pii = new Pii("測試者", "0000-123-456", "虛擬市測試區範例街1號");

    /** 測試用的軟體主金鑰。真正的 KMS 由 KmsKeyWrapperTest 在映像內測試。 */
    static class SoftwareKeyWrapper implements KeyWrapper {
        private final SecretKeySpec key = new SecretKeySpec(new byte[32], "AES");

        public byte[] wrap(byte[] dataKey, String context) {
            return AesGcm.encrypt(Security.getProvider("SunJCE"), key, dataKey, context);
        }

        public byte[] unwrap(byte[] wrapped, String context) {
            return AesGcm.decrypt(Security.getProvider("SunJCE"), key, wrapped, context);
        }
    }

    @Test
    void roundTrip() {
        var s = codec.encode("members", 1, pii);
        assertEquals(pii, codec.decode("members", 1, s));
        assertFalse(s.toString().contains("測試者") || s.toString().contains("0000-123-456") || s.toString().contains("範例街"));
    }

    @Test
    void sameContentEncryptsDifferently() {
        var a = codec.encode("members", 1, pii);
        var b = codec.encode("members", 1, pii);
        assertNotEquals(a.name(), b.name());
        assertNotEquals(a.key(), b.key());
    }

    @Test
    void ciphertextCannotMove() {
        var a = codec.encode("members", 1, pii);
        var b = codec.encode("members", 2, new Pii("另一位", "0000-654-321", "虛擬市測試區範例街2號"));
        // 只換地址、整列搬移、換資料表、欄位對調
        assertRejected("members", 2, new Stored(b.name(), b.phone(), a.address(), b.key()));
        assertRejected("members", 2, a);
        assertRejected("orders", 1, a);
        assertRejected("members", 1, new Stored(a.name(), a.address(), a.phone(), a.key()));
    }

    private void assertRejected(String table, long id, Stored s) {
        assertThrows(IllegalStateException.class, () -> codec.decode(table, id, s));
    }
}
