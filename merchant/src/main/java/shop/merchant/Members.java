package shop.merchant;

import java.util.List;
import java.util.Optional;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

@Repository
class Members {
    record Member(long id, String username, Pii profile) {
    }

    private static final String SELECT = "select id, username, name, phone, address, pii_key from members";

    private final JdbcClient db;
    private final PiiCodec codec;

    Members(JdbcClient db, PiiCodec codec) {
        this.db = db;
        this.codec = codec;
    }

    long create(String username, String passwordHash, Pii profile) {
        // 加密時需要編號，所以先取得編號再寫入
        long id = db.sql("select nextval(pg_get_serial_sequence('members', 'id'))").query(Long.class).single();
        var s = codec.encode("members", id, profile);
        db.sql("insert into members (id, username, password_hash, name, phone, address, pii_key) values (?, ?, ?, ?, ?, ?, ?)")
                .params(id, username, passwordHash, s.name(), s.phone(), s.address(), s.key()).update();
        return id;
    }

    Optional<Member> find(long id) {
        return db.sql(SELECT + " where id = :id").param("id", id).query(mapper()).optional();
    }

    List<Member> all() {
        return db.sql(SELECT + " order by id").query(mapper()).list();
    }

    private RowMapper<Member> mapper() {
        return (rs, n) -> new Member(rs.getLong("id"), rs.getString("username"), codec.decode("members", rs.getLong("id"),
                new PiiCodec.Stored(rs.getString("name"), rs.getString("phone"), rs.getString("address"), rs.getString("pii_key"))));
    }
}
