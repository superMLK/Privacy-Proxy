package shop.merchant;

/** 個資寫入與讀出資料庫時的轉換。所有個資都必須經過這裡，兩組的差別只在實作。 */
public interface PiiCodec {
    /** 資料庫中的四個欄位。明碼保存時 key 是 null。 */
    record Stored(String name, String phone, String address, String key) {
    }

    Stored encode(String table, long id, Pii pii);

    Pii decode(String table, long id, Stored stored);
}
