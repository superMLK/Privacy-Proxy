package shop.merchant;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(name = "merchant.pii-mode", havingValue = "plain")
class PlainPiiCodec implements PiiCodec {
    public Stored encode(String table, long id, Pii pii) {
        return new Stored(pii.name(), pii.phone(), pii.address(), null);
    }

    public Pii decode(String table, long id, Stored s) {
        return new Pii(s.name(), s.phone(), s.address());
    }
}
