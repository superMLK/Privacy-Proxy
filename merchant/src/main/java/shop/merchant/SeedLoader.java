package shop.merchant;

import java.io.File;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

/** 一次性的載入模式：把假資料經過正式的寫入路徑放進資料庫，然後結束。 */
@Component
@ConditionalOnProperty("merchant.seed-file")
class SeedLoader implements ApplicationRunner {
    record Seed(Admin admin, List<OrderController.Product> products, List<Member> members) {
    }

    record Admin(String username, String password) {
    }

    record Member(String username, String password, Pii profile, List<Order> orders) {
    }

    record Order(long productId, int quantity) {
    }

    private final JdbcClient db;
    private final Members members;
    private final OrderController orders;
    private final PasswordEncoder passwords;
    private final JsonMapper json;
    private final String file;

    SeedLoader(JdbcClient db, Members members, OrderController orders, PasswordEncoder passwords, JsonMapper json,
            @Value("${merchant.seed-file}") String file) {
        this.db = db;
        this.members = members;
        this.orders = orders;
        this.passwords = passwords;
        this.json = json;
        this.file = file;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (db.sql("select count(*) from admins").query(Long.class).single() > 0) {
            return;
        }
        var seed = json.readValue(new File(file), Seed.class);
        for (var p : seed.products()) {
            db.sql("insert into products (id, name, price) values (?, ?, ?)").params(p.id(), p.name(), p.price()).update();
        }
        for (var m : seed.members()) {
            long id = members.create(m.username(), passwords.encode(m.password()), m.profile());
            for (var o : m.orders()) {
                int price = seed.products().stream().filter(p -> p.id() == o.productId()).findFirst().orElseThrow().price();
                orders.insert(id, new OrderController.NewOrder(o.productId(), o.quantity(), m.profile()), price * o.quantity());
            }
        }
        db.sql("insert into admins (username, password_hash) values (?, ?)")
                .params(seed.admin().username(), passwords.encode(seed.admin().password())).update();
    }
}
