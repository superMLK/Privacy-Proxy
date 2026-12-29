import SwiftUI

struct HomeView: View {
    var body: some View {
        ScrollView {
            HomeContent()
        }
    }
}

// 與 ScrollView 分開，測試才能量到內容實際需要的高度。
struct HomeContent: View {
    static let title = "Privacy-Proxy 保管 App"
    static let message = "目前是骨架版本，還沒有任何功能。"
    static let spacing: CGFloat = 16
    static let padding: CGFloat = 16

    var body: some View {
        VStack(alignment: .leading, spacing: Self.spacing) {
            Text(Self.title)
                .font(.largeTitle.bold())
                .accessibilityAddTraits(.isHeader)
            Text(Self.message)
                .font(.body)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(Self.padding)
    }
}

#Preview {
    HomeView()
}
