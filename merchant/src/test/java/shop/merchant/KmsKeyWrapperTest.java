package shop.merchant;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

/** 在商戶映像內，對初始化容器建立的真實 token 執行（make test-kms）。 */
@Tag("kms")
class KmsKeyWrapperTest {
    // 與正式程式相同，整個程序只初始化一次 PKCS#11
    private static final KmsKeyWrapper KMS = create();

    private static KmsKeyWrapper create() {
        try {
            return new KmsKeyWrapper("/usr/lib/softhsm/libsofthsm2.so",
                    Files.readString(Path.of("/run/merchant/merchant.kms.pin")).strip());
        } catch (Exception e) {
            throw new IllegalStateException(e);
        }
    }

    @Test
    void wrapsWithAadAndSurvivesRejection() {
        byte[] key = new byte[32];
        key[0] = 7;
        byte[] wrapped = KMS.wrap(key, "members/1");
        assertArrayEquals(key, KMS.unwrap(wrapped, "members/1"));
        assertThrows(IllegalStateException.class, () -> KMS.unwrap(wrapped, "members/2"));
        // 被拒絕之後金鑰仍然可以使用
        assertArrayEquals(key, KMS.unwrap(wrapped, "members/1"));
    }

    @Test
    void masterKeyCannotBeExported() {
        assertNull(KMS.masterKey().getEncoded());
    }
}
