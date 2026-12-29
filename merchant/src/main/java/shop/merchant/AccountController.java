package shop.merchant;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.nio.charset.StandardCharsets;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
class AccountController {
    record Register(
            @NotNull @Pattern(regexp = "[a-zA-Z0-9_]{3,30}") String username,
            @NotNull @Size(min = 8) String password,
            @NotNull @Valid Pii profile) {
    }

    record Login(@NotBlank String username, @NotBlank String password) {
    }

    record Created(long id) {
    }

    private record Account(long id, String passwordHash) {
    }

    private final JdbcClient db;
    private final Members members;
    private final PasswordEncoder passwords;
    private final String unknownUserHash;
    private final HttpSessionSecurityContextRepository contexts = new HttpSessionSecurityContextRepository();

    AccountController(JdbcClient db, Members members, PasswordEncoder passwords) {
        this.db = db;
        this.members = members;
        this.passwords = passwords;
        this.unknownUserHash = passwords.encode("unknown");
    }

    @PostMapping("/register")
    @ResponseStatus(HttpStatus.CREATED)
    Created register(@Valid @RequestBody Register r) {
        // BCrypt 只接受 72 個位元組；一個中文字佔 3 個，所以不能用字元數判斷
        if (r.password().getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        try {
            return new Created(members.create(r.username(), passwords.encode(r.password()), r.profile()));
        } catch (DuplicateKeyException e) {
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        }
    }

    @PostMapping("/login")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void login(@Valid @RequestBody Login login, HttpServletRequest request, HttpServletResponse response) {
        signIn("members", "ROLE_MEMBER", login, request, response);
    }

    @PostMapping("/admin/login")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void adminLogin(@Valid @RequestBody Login login, HttpServletRequest request, HttpServletResponse response) {
        signIn("admins", "ROLE_ADMIN", login, request, response);
    }

    @PostMapping("/logout")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void logout(HttpServletRequest request) {
        request.getSession().invalidate();
    }

    @GetMapping("/me")
    Members.Member me(Authentication auth) {
        return members.find(Long.parseLong(auth.getName())).orElseThrow();
    }

    private void signIn(String table, String role, Login login, HttpServletRequest request, HttpServletResponse response) {
        var account = db.sql("select id, password_hash from " + table + " where username = :username")
                .param("username", login.username()).query(Account.class).optional();
        // 帳號不存在時也比對一次，避免從回應時間分辨帳號是否存在
        boolean ok = passwords.matches(login.password(), account.map(Account::passwordHash).orElse(unknownUserHash));
        if (!ok || account.isEmpty()) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED);
        }
        var old = request.getSession(false);
        if (old != null) {
            old.invalidate();
        }
        var context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(
                account.get().id(), null, AuthorityUtils.createAuthorityList(role)));
        SecurityContextHolder.setContext(context);
        contexts.saveContext(context, request, response);
    }
}
