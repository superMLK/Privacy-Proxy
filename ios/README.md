# Privacy-Proxy 保管 App（iOS）

這是一個只有首頁的骨架 App，用來確認「建置、測試、安裝進 iPhone」這條流程走得通。它不連網路、不要求任何權限，也沒有使用第三方套件。

## 專案結構

```
ios/
├── PrivacyProxy.xcodeproj/        專案設定
├── PrivacyProxy/                  App 原始碼
│   ├── PrivacyProxyApp.swift
│   └── HomeView.swift
├── PrivacyProxyTests/             單元測試
│   ├── HomeViewTests.swift
│   └── InfoPlistTests.swift
├── Config.xcconfig                公開的建置設定
├── Local.xcconfig.example         個人設定的範本
└── README.md
```

和 Android 對照著看：

| iOS | Android／Java 中相近的東西 |
|---|---|
| `.xcodeproj` | Gradle 的 `settings.gradle` 加上各個 `build.gradle` |
| target（`PrivacyProxy`、`PrivacyProxyTests`） | app 模組與它的 test source set |
| scheme | Android Studio 的 Run Configuration |
| `.xcconfig` | `gradle.properties` |
| `Local.xcconfig` | `local.properties`（只存在自己電腦上） |
| bundle identifier | `applicationId` |
| `Info.plist` | `AndroidManifest.xml` 的一部分（名稱、版本、權限說明） |
| SwiftUI | Jetpack Compose，寫法也接近 React 的函式元件 |

## 每個檔案的用途

- `PrivacyProxy/PrivacyProxyApp.swift`：程式進入點。標了 `@main` 的型別相當於 Java 的 `main` 方法所在之處；它只做一件事，就是開一個視窗並放入 `HomeView`。
- `PrivacyProxy/HomeView.swift`：首頁畫面。`body` 相當於 React 元件的 render 結果。`HomeView` 只負責提供可捲動的外框（`ScrollView`），文字放在 `HomeContent`。兩者分開是為了讓測試能量到內容實際需要的高度。`.accessibilityAddTraits(.isHeader)` 是告訴 VoiceOver（相當於 Android 的 TalkBack）這行是標題。`#Preview` 是給 Xcode 即時預覽用的，相當於 Compose 的 `@Preview`。
- `PrivacyProxyTests/HomeViewTests.swift`：確認在最大的無障礙字級、320 與 375 兩種畫面寬度下，版面會變高、文字沒有被截斷，而且內容超出畫面時可以捲動。做法是拿 SwiftUI 實際排出的高度，和另外用 UIKit 算出的「完整顯示所有文字需要的高度」比較。修改首頁的文字樣式、間距或新增元件時，測試裡的 `requiredHeight` 要跟著改。
- `PrivacyProxyTests/InfoPlistTests.swift`：確認 App 的 `Info.plist` 沒有任何權限用途說明（名稱以 `UsageDescription` 結尾的鍵）。測試使用 Swift Testing，`@Test` 相當於 JUnit 的 `@Test`，`#expect` 相當於 assert。
- `Config.xcconfig`：所有人共用的設定，包含預設的 bundle identifier。它最後一行會「如果檔案存在」就引入 `Local.xcconfig`。
- `Local.xcconfig.example`：個人設定的範本。
- `PrivacyProxy.xcodeproj/project.pbxproj`：專案檔。`PrivacyProxy/` 與 `PrivacyProxyTests/` 兩個資料夾使用資料夾同步，所以在裡面新增 `.swift` 檔案就會自動納入建置，不需要修改專案檔。
- `PrivacyProxy.xcodeproj/xcshareddata/xcschemes/PrivacyProxy.xcscheme`：共享的 scheme，讓每個人與指令列都能用同一套建置與測試設定。

`Info.plist` 沒有實體檔案，它是建置時由專案設定自動產生的。

## 在模擬器執行

1. 用 Xcode（26 以上）開啟 `ios/PrivacyProxy.xcodeproj`。
2. 在視窗上方的工具列確認 scheme 是 `PrivacyProxy`，執行目標選任一個 iPhone 模擬器。
3. 按 `Cmd + R`。模擬器執行不需要 Apple 帳號。

## 以免費 Apple 帳號安裝到 iPhone

iPhone 需要是 iOS 18.0 以上。

1. 在 Xcode 的設定（`Cmd + ,`）裡的帳號頁面登入你的 Apple 帳號。
2. 在 `ios/` 資料夾複製範本：

   ```sh
   cp Local.xcconfig.example Local.xcconfig
   ```

3. 編輯 `Local.xcconfig`：
   - `APP_BUNDLE_ID` 換成只有你會用的字串，例如 `io.github.你的帳號.custody`（請用英數字、句點與連字號）。免費帳號需要唯一的 ID。
   - `DEVELOPMENT_TEAM` 填你的 10 碼團隊代號。

4. 取得團隊代號的方法：在 Xcode 點選專案，進入 `PrivacyProxy` target 的「Signing & Capabilities」，在 Team 選你的個人團隊。**這個動作會讓 Xcode 把 `DEVELOPMENT_TEAM = …` 寫進 `project.pbxproj`，而 `project.pbxproj` 是會被 Git 追蹤的檔案。** 請打開 `project.pbxproj` 搜尋 `DEVELOPMENT_TEAM`，把那 10 碼抄到 `Local.xcconfig`，然後刪除 `project.pbxproj` 裡所有 `DEVELOPMENT_TEAM` 的行。提交前可以用 `git diff` 再確認一次。之後不要再從 Signing 畫面選 Team。
5. 用傳輸線把 iPhone 接到 Mac，在手機上選擇信任這台電腦。
6. 在 iPhone 開啟開發人員模式：「設定」→「隱私權與安全性」→「開發者模式」，依畫面指示重新開機。如果看不到這個選項，先讓手機接著 Mac 並在 Xcode 選它為執行目標。
7. 在 Xcode 把執行目標選成你的 iPhone，按 `Cmd + R`。
8. 第一次開啟時如果手機顯示不受信任的開發者，到「設定」→「一般」→「VPN 與裝置管理」，點選你的 Apple 帳號並選擇信任，再開一次 App。

免費帳號簽署的 App **7 天後會到期**而無法開啟，屆時接上 Mac 再按一次 `Cmd + R` 重新安裝即可。

## 用指令執行測試

在 `ios/` 資料夾執行：

```sh
xcodebuild test -project PrivacyProxy.xcodeproj -scheme PrivacyProxy \
  -destination 'platform=iOS Simulator,name=iPhone 17,OS=26.0' \
  -collect-test-diagnostics never \
  CODE_SIGNING_ALLOWED=NO
```

- 這相當於 `./gradlew connectedAndroidTest`，需要模擬器。
- `CODE_SIGNING_ALLOWED=NO` 表示不簽章，所以不需要 Apple 帳號。
- `-collect-test-diagnostics never` 讓測試失敗時不收集模擬器診斷資料；沒加的話，失敗時可能要多等好幾分鐘。
- 如果你的電腦沒有 iPhone 17 或 iOS 26.0 的模擬器，用 `xcrun simctl list devices available` 查看現有的裝置，再修改 `-destination`。
