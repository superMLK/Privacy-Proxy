import Foundation
import Testing

struct InfoPlistTests {
    @Test func 沒有任何權限用途說明() throws {
        // 測試跑在 App 行程裡，所以 Bundle.main 就是 App 本身。
        let info = try #require(Bundle.main.infoDictionary)
        // 先確認讀到的是 App 的 Info.plist，避免空內容讓下一行假通過。
        #expect(info["CFBundleExecutable"] as? String == "PrivacyProxy")
        #expect(info.keys.filter { $0.hasSuffix("UsageDescription") } == [])
    }
}
