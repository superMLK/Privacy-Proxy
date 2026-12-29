package shop.merchant;

import java.security.GeneralSecurityException;
import java.security.Key;
import java.security.KeyStore;
import java.security.Provider;
import java.security.Security;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** 以 PKCS#11 使用 KMS 內的主金鑰。程式只拿得到金鑰的參照，拿不到金鑰內容。 */
@Component
@ConditionalOnProperty(name = "merchant.pii-mode", havingValue = "encrypted")
class KmsKeyWrapper implements KeyWrapper {
    private final Provider provider;
    private final Key masterKey;

    KmsKeyWrapper(@Value("${merchant.kms.library:/usr/lib/softhsm/libsofthsm2.so}") String library,
            @Value("${merchant.kms.pin}") String pin) throws Exception {
        provider = Security.getProvider("SunPKCS11")
                .configure("--name=kms\nlibrary=" + library + "\nslotListIndex=0\n");
        var store = KeyStore.getInstance("PKCS11", provider);
        store.load(null, pin.toCharArray());
        masterKey = store.getKey("master", null);
        if (masterKey == null) {
            throw new GeneralSecurityException("KMS 內找不到主金鑰");
        }
    }

    Key masterKey() {
        return masterKey;
    }

    // 一律帶 AAD：SoftHSM 2.6.1 在沒有 AAD 的 GCM 會當機
    public byte[] wrap(byte[] dataKey, String context) {
        return AesGcm.encrypt(provider, masterKey, dataKey, context);
    }

    public byte[] unwrap(byte[] wrapped, String context) {
        return AesGcm.decrypt(provider, masterKey, wrapped, context);
    }
}
