package shop.merchant;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import java.time.OffsetDateTime;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
class OrderController {
    record Product(long id, String name, int price) {
    }

    record NewOrder(long productId, @Min(1) @Max(99) int quantity, @NotNull @Valid Pii recipient) {
    }

    record Summary(long id, String product, int quantity, int total, String status, OffsetDateTime createdAt) {
    }

    record Detail(long id, String product, int quantity, int total, String status, OffsetDateTime createdAt, Pii recipient) {
    }

    private static final String SELECT = """
            select o.id, p.name as product, o.quantity, o.total, o.status, o.created_at,
                   o.name, o.phone, o.address, o.pii_key
            from orders o join products p on p.id = o.product_id
            """;

    private final JdbcClient db;
    private final PiiCodec codec;
    private final Members members;

    OrderController(JdbcClient db, PiiCodec codec, Members members) {
        this.db = db;
        this.codec = codec;
        this.members = members;
    }

    @GetMapping("/products")
    List<Product> products() {
        return db.sql("select id, name, price from products order by id").query(Product.class).list();
    }

    @PostMapping("/orders")
    @ResponseStatus(HttpStatus.CREATED)
    AccountController.Created create(@Valid @RequestBody NewOrder order, Authentication auth) {
        int price = db.sql("select price from products where id = :id").param("id", order.productId())
                .query(Integer.class).optional()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.BAD_REQUEST));
        return new AccountController.Created(insert(Long.parseLong(auth.getName()), order, price * order.quantity()));
    }

    long insert(long memberId, NewOrder order, int total) {
        long id = db.sql("select nextval(pg_get_serial_sequence('orders', 'id'))").query(Long.class).single();
        var s = codec.encode("orders", id, order.recipient());
        db.sql("""
                insert into orders (id, member_id, product_id, quantity, total, name, phone, address, pii_key)
                values (?, ?, ?, ?, ?, ?, ?, ?, ?)""")
                .params(id, memberId, order.productId(), order.quantity(), total, s.name(), s.phone(), s.address(), s.key())
                .update();
        return id;
    }

    @GetMapping("/orders")
    List<Summary> search(@RequestParam(defaultValue = "") String keyword, Authentication auth) {
        String sql = "select o.id, p.name as product, o.quantity, o.total, o.status, o.created_at"
                + " from orders o join products p on p.id = o.product_id"
                + " where o.member_id = " + Long.parseLong(auth.getName())
                + " and p.name ilike '%" + keyword + "%' order by 1 desc";
        return db.sql(sql).query(Summary.class).list();
    }

    @GetMapping("/orders/{id}")
    Detail detail(@PathVariable long id) {
        return db.sql(SELECT + " where o.id = :id").param("id", id).query(detailMapper()).optional()
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
    }

    @GetMapping("/admin/orders")
    List<Detail> allOrders() {
        return db.sql(SELECT + " order by o.id desc").query(detailMapper()).list();
    }

    @GetMapping("/admin/members")
    List<Members.Member> allMembers() {
        return members.all();
    }

    private RowMapper<Detail> detailMapper() {
        return (rs, n) -> new Detail(rs.getLong("id"), rs.getString("product"), rs.getInt("quantity"), rs.getInt("total"),
                rs.getString("status"), rs.getObject("created_at", OffsetDateTime.class),
                codec.decode("orders", rs.getLong("id"), new PiiCodec.Stored(
                        rs.getString("name"), rs.getString("phone"), rs.getString("address"), rs.getString("pii_key"))));
    }
}
