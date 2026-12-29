package shop.merchant;

import java.nio.charset.StandardCharsets;
import java.security.Provider;
import java.security.SecureRandom;
import java.security.Security;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.SecretKey;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** 信封加密：每一列有自己的資料金鑰，資料金鑰以 KMS 的主金鑰加密後存在同一列。 */
@Component
@ConditionalOnProperty(name = "merchant.pii-mode", havingValue = "encrypted")
class EncryptedPiiCodec implements PiiCodec {
    private static final SecureRandom RANDOM = new SecureRandom();
    private final Provider jdk = Security.getProvider("SunJCE");
    private final KeyWrapper keys;

    EncryptedPiiCodec(KeyWrapper keys) {
        this.keys = keys;
    }

    public Stored encode(String table, long id, Pii pii) {
        byte[] raw = new byte[32];
        RANDOM.nextBytes(raw);
        var key = new SecretKeySpec(raw, "AES");
        String wrapped = Base64.getEncoder().encodeToString(keys.wrap(raw, row(table, id)));
        Arrays.fill(raw, (byte) 0);
        return new Stored(encrypt(key, pii.name(), table, id, "name"), encrypt(key, pii.phone(), table, id, "phone"),
                encrypt(key, pii.address(), table, id, "address"), wrapped);
    }

    public Pii decode(String table, long id, Stored s) {
        var key = new SecretKeySpec(keys.unwrap(Base64.getDecoder().decode(s.key()), row(table, id)), "AES");
        return new Pii(decrypt(key, s.name(), table, id, "name"), decrypt(key, s.phone(), table, id, "phone"),
                decrypt(key, s.address(), table, id, "address"));
    }

    private static String row(String table, long id) {
        return table + "/" + id;
    }

    private String encrypt(SecretKey key, String value, String table, long id, String field) {
        return Base64.getEncoder().encodeToString(AesGcm.encrypt(
                jdk, key, value.getBytes(StandardCharsets.UTF_8), row(table, id) + "/" + field));
    }

    private String decrypt(SecretKey key, String value, String table, long id, String field) {
        return new String(AesGcm.decrypt(
                jdk, key, Base64.getDecoder().decode(value), row(table, id) + "/" + field), StandardCharsets.UTF_8);
    }
}
