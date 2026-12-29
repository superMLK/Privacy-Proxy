package shop.merchant;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

/** 可讀的個資。 */
public record Pii(
        @NotBlank @Size(max = 50) String name,
        @NotBlank @Size(max = 30) String phone,
        @NotBlank @Size(max = 200) String address) {
}
