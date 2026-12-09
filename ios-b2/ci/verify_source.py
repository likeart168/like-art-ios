#!/usr/bin/env python3
import json, pathlib, plistlib, re
root = pathlib.Path('ios-b2')
# CLIPS16: stop the signed build if native playback policies regress.
import runpy
runpy.run_path(str(root / 'ci/verify_clips_playback.py'), run_name='__main__')
runpy.run_path(str(root / 'ci/verify_admin_navigation.py'), run_name='__main__')
swift = '\n'.join(p.read_text() for p in (root / 'Sources').rglob('*.swift'))
bridge_source = (root / 'Sources/Bridge/JSBridge.swift').read_text()
bridge_js = (root / 'Resources/session-bridge.js').read_text()
assert 'forResource: "session-bridge"' in bridge_source and 'window.LikeAppNative' in bridge_js
assert "likeArtSession.postMessage(snapshot())" in bridge_js
for label, pattern in [('tab items', r'\.tabItem'), ('KeychainStore', r'kSecClassGenericPassword'), ('APNs registration', r'/api/auth/push-register'), ('deletion status', r'/api/auth/deletion-status'), ('request deletion', r'request-deletion'), ('cancel deletion', r'cancel-deletion'), ('domain whitelist', r'\["like-art.com", "www.like-art.com"\]'), ('UA', r'LikeArtApp/1.0'), ('native table', r'UITableView'), ('cookie store', r'httpCookieStore')]:
    count = len(re.findall(pattern, swift))
    assert count > 0, label
    print(f'PASS {label}: {count}')

# A196: 底部菜单改为服务端配置驱动（/api/app-tabs），且必须有内置兜底默认值
assert 'AppTabsStore.shared' in swift, 'tabs store wiring'
assert 'api/app-tabs' in swift, 'tabs config api'
assert 'AppTabItem(key: "shop"' in swift, 'built-in tab fallback'
assert '.tabItem' in swift and 'ForEach' in swift, 'dynamic tab rendering'
assert 'tabIndex(for:' in swift, 'tab lookup by key (push/deeplink must survive reordering)'
print('PASS config-driven tab bar (app-tabs api + fallback + key-based lookup)')
info = plistlib.loads((root/'Info.plist').read_bytes())
assert info['CFBundleDisplayName'] == 'Like Art'
assert info['ITSAppUsesNonExemptEncryption'] is False
assert len(info['UISupportedInterfaceOrientations~ipad']) == 4
for key in ['NSCameraUsageDescription', 'NSMicrophoneUsageDescription', 'NSFaceIDUsageDescription']:
    assert len(info[key].split(' / ')) == 3
assert (root/'Resources/Base.lproj/LaunchScreen.storyboard').exists()
privacy = plistlib.loads((root/'Resources/PrivacyInfo.xcprivacy').read_bytes())
assert not privacy['NSPrivacyTracking'] and not privacy['NSPrivacyTrackingDomains']
assert len(privacy['NSPrivacyCollectedDataTypes']) == 9
icons=json.loads((root/'Resources/Assets.xcassets/AppIcon.appiconset/Contents.json').read_text())['images']
for size in [76,152,167,1024]:
    assert any(x['filename']==f'icon-{size}.png' for x in icons)
print('PASS source Info.plist, three languages, launch screen, privacy manifest and all iPad icon sizes')

# ENTRY207: check archive, descriptor, Swift anchors and Info.plist together.
import hashlib, zipfile
meta = json.loads((root/'Resources/v6-pack.json').read_text())
pak = root/'Resources/v6-base-assets.pak'
assert pak.stat().st_size == meta['bytes']
assert hashlib.sha256(pak.read_bytes()).hexdigest() == meta['sha256']
with zipfile.ZipFile(pak) as archive:
    assert json.loads(archive.read('manifest.json'))['version'] == meta['version']
    assert all(e.compress_type == zipfile.ZIP_STORED for e in archive.infolist())
assert f'expectedSize: Int64 = {meta["bytes"]}' in swift
assert f'packVersion = "{meta["version"]}"' in swift
assert f'packSHA256 = "{meta["sha256"]}"' in swift
assert info['V6PackVersion'] == meta['version']
assert info['V6PackSize'] == meta['bytes']
assert info['V6PackSHA256'] == meta['sha256']
for symbol in ['setURLSchemeHandler', 'WorldPack.shared', 'PackShim.script', 'preparationLock', 'verifyChecksum(fileURL)']:
    assert symbol in swift, symbol
with zipfile.ZipFile(pak) as archive:
    manifest = json.loads(archive.read('manifest.json'))
    assert len(manifest['files']) == len(archive.namelist()) - 1
    for entry in manifest['files']:
        data = archive.read(entry['path'])
        assert len(data) == entry['bytes']
        assert hashlib.sha256(data).hexdigest() == entry['sha256']
    queries = json.loads((root/'Resources/v6-pack-queries.json').read_text())
    base_paths = {e['path'] for e in manifest['files']}
extra_meta = json.loads((root/'Resources/v6-room-pack.json').read_text())
extra_pak = root/'Resources/v6-room-assets.pak'
assert extra_pak.stat().st_size == extra_meta['bytes']
assert hashlib.sha256(extra_pak.read_bytes()).hexdigest() == extra_meta['sha256']
assert f'supplementalSize: Int64 = {extra_meta["bytes"]}' in swift
assert f'supplementalSHA256 = "{extra_meta["sha256"]}"' in swift
assert 'entry.supplemental ? supplementalHandle : handle' in swift
assert 'e.supplemental ? supplementalHandle : handle' in swift
with zipfile.ZipFile(extra_pak) as archive:
    manifest = json.loads(archive.read('manifest.json'))
    assert manifest['version'] == extra_meta['version']
    assert all(e.compress_type == zipfile.ZIP_STORED for e in archive.infolist())
    assert len(manifest['files']) == len(archive.namelist()) - 1
    extra_paths = {e['path'] for e in manifest['files']}
    assert not base_paths & extra_paths, 'Supplement must never shadow a base entry'
    for entry in manifest['files']:
        data = archive.read(entry['path'])
        assert len(data) == entry['bytes'] and hashlib.sha256(data).hexdigest() == entry['sha256']
    assert set(queries) == base_paths | extra_paths
print('PASS bundled archive/descriptor/Swift/Info.plist and every entry SHA-256 contract')

# SHELL-RECOVERY: restore the last known-good release path: HTTPS first; pack remains DEBUG-only.
market = (root / 'Sources/Tabs/MarketplaceTab.swift').read_text()
app_source = (root / 'Sources/App.swift').read_text()
assert 'static let bundledWorldPackEnabled = false' in market
assert 'if NativeReleasePolicy.packAllowed(for: url) {' in market
assert 'WorldPack.shared.prepareAsync { ready in' in market
assert 'elapsed <= 1.5' in market and 'pack preparation exceeded 1.5s' in market
assert 'WorldPackRecovery.messageName' in market and 'nopack' in market
assert 'WorldPack.shared.prepareAsync { ready in' not in app_source
assert 'if session.selectedTab == idx' in app_source
project = (root / 'project.yml').read_text()
assert "MARKETING_VERSION: '2.0.3'" in project
assert project.count('"**/*.bak*"') == 2
print('PASS 2.0.3 TestFlight train, safe HTTPS release path, lazy tabs and no global archive warm-up')

# IMMERSIVE19: retain inline playback, native entry points and route-scoped layout.
assert 'final class ClipsViewportWebView: WKWebView' in market
assert '.ignoresSafeArea(.container, edges: clipsImmersive ? .vertical : [])' in market
assert '.toolbarBackground(clipsImmersive ? .hidden : .visible, for: .navigationBar, .tabBar)' in market
assert 'path != "/clips/upload"' in market
assert 'likeart-clips-insets-19' in market and 'safeAreaInsets.top' in market
assert 'event.origin !== location.origin' in market
assert 'ShareLink' in market and 'native.profile' in market
print('PASS IMMERSIVE19 full viewport, floating native bars, upload exclusion and same-origin safe-area bridge')
assert 'initialNavigation.finish(defaultURL: target)' in market
assert 'initialNavigation.request(destination.url)' in market
assert 'initialNavigation.cancel()' in market
print('PASS requested deep links wait for transport setup, latest destination wins, late completion cannot reload')

assert market.count('session.destinationTab == tab') == 2, 'deep links must stay in their target tab at initial/update load'
assert 'detail.domain == NSURLErrorDomain && detail.code == NSURLErrorCancelled' in market
assert 'attempts < WebNavigationPolicy.maximumRetries' in market and 'guard !disposed, navigation === currentNavigation' in market
assert 'retryInterval: TimeInterval = 30' in market and 'lastRetryAt' in market
print('PASS world navigation target, stale-error isolation and two persistent manual retries')

transport = (root/'Resources/world-pack-transport.js').read_text()
handler = (root/'Sources/Pack/PackMessageHandler.swift').read_text()
assert 'WKScriptMessageHandlerWithReply' in handler
assert 'origin.protocol == "https"' in handler and '"like-art.com", "www.like-art.com"' in handler
assert 'inFlight < 4' in handler and 'active < 2' in transport
assert '1024 * 1024' in (root/'Sources/Pack/WorldPack.swift').read_text()
assert 'likeartpack://' not in transport, 'native reads must not depend on cross-scheme fetch/XHR'
assert 'applicationNameForUserAgent = "LikeArtApp/1.0"' in market
assert 'evaluateJavaScript("navigator.userAgent")' not in market
print('PASS origin-checked bounded native transport and direct UA configuration')
