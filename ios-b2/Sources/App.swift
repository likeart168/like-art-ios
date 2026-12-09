import SwiftUI

func tr(_ zh: String, _ en: String, _ ru: String) -> String {
    let language = Locale.preferredLanguages.first ?? "en"
    return language.hasPrefix("zh") ? zh : language.hasPrefix("ru") ? ru : en
}

@main
struct LikeArtApp: App {
    init() {
        AppTheme.configure()
        #if DEBUG
        if ProcessInfo.processInfo.environment["IOS_SHELL_NAV_CHECKS"] == "1" {
            Task { await worldEntryNativeChecks20() }
        }
        // Deterministic cold deep link for real simulator capture; no page fixture.
        if let capture = ProcessInfo.processInfo.environment["STORE_CAPTURE_PATH"], capture != "profile",
           let target = URL(string: "https://like-art.com" + capture) {
            if ProcessInfo.processInfo.environment["WORLD_CAPTURE_FLOW"] == "shop-first" {
                DispatchQueue.main.asyncAfter(deadline: .now() + 4) { AppSession.shared.open(target) }
            } else { AppSession.shared.open(target) }
        }
        #endif
    }
    @State private var captureProfile = false
    @UIApplicationDelegateAdaptor(PushDelegate.self) private var delegate
    @StateObject private var session = AppSession.shared
    @StateObject private var tabs = AppTabsStore.shared
    @Environment(\.scenePhase) private var scenePhase

    /// A196: 按配置渲染每个 Tab（web → WebView；native → 原生页）
    @ViewBuilder
    private func tabContent(_ item: AppTabItem, index: Int) -> some View {
        switch item.nativeKey ?? "" {
        case "messages":
            MessagesTab()
        case "profile":
            ProfileTab()
        default:
            if let s = item.url, let u = URL(string: s) {
                WebTab(url: u, title: item.labelText(), tab: index, tabKey: item.key)
            } else {
                WebTab(url: URL(string: "https://like-art.com/?app=1")!, title: item.labelText(), tab: index, tabKey: item.key)
            }
        }
    }
    var body: some Scene {
        WindowGroup {
            Group {
                if session.ending {
                    ProgressView().task { await session.finishInterruptedLogout() }
                } else if session.locked {
                    VStack(spacing: 24) {
                        BrandMark(size: 96)
                        Image(systemName: "faceid").font(.largeTitle).foregroundStyle(AppTheme.tint)
                        Text("Like Art").font(.largeTitle)
                        Button(tr("生物识别登录", "Sign in with biometrics", "Войти по биометрии")) {
                            Task { do { try await session.unlock() } catch { session.error = error.localizedDescription } }
                        }
                        Button(tr("使用其他账号", "Use another account", "Другой аккаунт")) { Task { await session.signOut() } }
                        if let error = session.error { Text(error).font(.footnote).multilineTextAlignment(.center) }
                    }.padding(28).buttonStyle(ArtPrimaryButton()).frame(maxWidth: .infinity, maxHeight: .infinity).background(AppTheme.paper)
                } else {
                    // A196: 底部菜单由服务端配置驱动（/api/app-tabs），可随时改、可隐藏
                    TabView(selection: $session.selectedTab) {
                        ForEach(Array(tabs.tabs.enumerated()), id: \.element.key) { idx, item in
                            // A WebKit world, clips feed and community feed each own a
                            // sizeable renderer. SwiftUI may construct every TabView
                            // child during the first render, which starts all five
                            // navigations together and lets the world archive compete
                            // with the other pages. Keep inactive tabs as inert views;
                            // their route is restored by TabNavigationHistory when the
                            // player selects them.
                            Group {
                                if session.selectedTab == idx {
                                    tabContent(item, index: idx)
                                } else {
                                    Color.clear
                                }
                            }
                                .tabItem { Label(item.labelText(), systemImage: item.icon) }
                                .tag(idx)
                        }
                    }
                    .onAppear { AppTabsStore.shared.load() }
                    .onChange(of: scenePhase) { phase in
                        if phase == .active { session.recoverProtectedSession(); AppTabsStore.shared.load() }
                    }
                }
            }
            .tint(AppTheme.tint)
            .foregroundStyle(AppTheme.ink)
            .environmentObject(session)
            .sheet(isPresented: $captureProfile) { ProfileTab().environmentObject(session) }
            .onAppear {
                #if DEBUG
                if let capture = ProcessInfo.processInfo.environment["STORE_CAPTURE_PATH"] {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
                        if capture == "profile" { captureProfile = true }
                        // Non-profile capture routes are initialized before the first WebView.
                    }
                }
                #endif
            }
            .onOpenURL { session.open($0) }
            .onContinueUserActivity(NSUserActivityTypeBrowsingWeb) { activity in
                if let url = activity.webpageURL { session.open(url) }
            }
        }
    }
}
