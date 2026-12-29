import SwiftUI
import Testing
import UIKit
@testable import PrivacyProxy

@MainActor
struct HomeViewTests {
    // 320 與 375 是 iPhone SE 各代的畫面寬度（單位 point）。
    @Test(arguments: [320.0, 375.0] as [CGFloat])
    func 最大無障礙字級時版面變高且文字沒有被截斷(width: CGFloat) {
        let normal = actualHeight(width: width, size: .large)
        let largest = actualHeight(width: width, size: .accessibility5)
        #expect(largest > normal)

        // 1 point 是排版進位誤差；任何一行被截掉都遠大於這個值。
        #expect(normal >= requiredHeight(width: width, category: .large) - 1)
        #expect(largest >= requiredHeight(width: width, category: .accessibilityExtraExtraExtraLarge) - 1)
    }

    @Test func 內容超出畫面時可以捲動() async throws {
        let scene = try #require(UIApplication.shared.connectedScenes.first as? UIWindowScene)
        let window = UIWindow(windowScene: scene)
        // 故意用很矮的視窗，讓內容一定放不下。
        window.frame = CGRect(x: 0, y: 0, width: 320, height: 200)
        window.rootViewController = UIHostingController(rootView: HomeView().dynamicTypeSize(.accessibility5))
        window.isHidden = false
        defer { window.isHidden = true }
        try await Task.sleep(for: .milliseconds(500))

        func scrollView(in view: UIView) -> UIScrollView? {
            view as? UIScrollView ?? view.subviews.lazy.compactMap { scrollView(in: $0) }.first
        }
        let found = try #require(scrollView(in: window))
        #expect(found.contentSize.height > found.bounds.height)
    }

    /// SwiftUI 實際排出來的高度。
    private func actualHeight(width: CGFloat, size: DynamicTypeSize) -> CGFloat {
        let host = UIHostingController(rootView: HomeContent().dynamicTypeSize(size))
        return host.sizeThatFits(in: CGSize(width: width, height: .greatestFiniteMagnitude)).height
    }

    /// 不經過 SwiftUI，直接用 UIKit 算出完整顯示所有文字所需的高度。
    private func requiredHeight(width: CGFloat, category: UIContentSizeCategory) -> CGFloat {
        let traits = UITraitCollection(preferredContentSizeCategory: category)
        let textWidth = width - HomeContent.padding * 2

        func height(_ text: String, _ style: UIFont.TextStyle, bold: Bool = false) -> CGFloat {
            var font = UIFont.preferredFont(forTextStyle: style, compatibleWith: traits)
            if bold, let descriptor = font.fontDescriptor.withSymbolicTraits(.traitBold) {
                font = UIFont(descriptor: descriptor, size: 0)
            }
            return (text as NSString).boundingRect(
                with: CGSize(width: textWidth, height: .greatestFiniteMagnitude),
                options: .usesLineFragmentOrigin,
                attributes: [.font: font],
                context: nil
            ).height
        }

        return height(HomeContent.title, .largeTitle, bold: true)
            + height(HomeContent.message, .body)
            + HomeContent.spacing + HomeContent.padding * 2
    }
}
