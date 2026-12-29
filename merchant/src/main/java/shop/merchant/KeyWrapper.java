package shop.merchant;

/** 以主金鑰加密資料金鑰。context 綁定資料列，換到其他資料列就無法解開。 */
interface KeyWrapper {
    byte[] wrap(byte[] dataKey, String context);

    byte[] unwrap(byte[] wrapped, String context);
}
