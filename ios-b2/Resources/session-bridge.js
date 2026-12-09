// Invoked only for the two first-party HTTPS origins by the native host.
// A missing key is an observation. Only removing an existing credential leaves
// a sign-out receipt. The receipt contains an opaque fingerprint, never a token.
(function reconcile(saved, stamp, platform, language) {
  if (window !== window.top || !['https://like-art.com', 'https://www.like-art.com'].includes(location.origin)) return null;
  try {
    const store = window.localStorage;
    const key = 'auth_token', receipt = 'likeart.native.signedOut.v1';
    let bridge = window.__likeartSessionV1;
    if (!bridge) {
      bridge = window.__likeartSessionV1 = {stamp: ''};
      const set = Storage.prototype.setItem, remove = Storage.prototype.removeItem, clear = Storage.prototype.clear;
      function notify() {
        if (platform !== 'ios') return;
        const current = store.getItem(key) || '';
        if (window.LikeAppNative) window.LikeAppNative.token = current;
        window.webkit.messageHandlers.likeArtSession.postMessage(snapshot());
      }
      function changed(old) {
        const current = store.getItem(key) || '';
        if (current) remove.call(store, receipt);
        else if (old && bridge.stamp) set.call(store, receipt, bridge.stamp);
        if (platform === 'ios') Promise.resolve().then(notify);
      }
      Storage.prototype.setItem = function(k, v) {
        const track = this === store && k === key, old = track && store.getItem(key);
        set.call(this, k, v);
        if (track) changed(old);
      };
      Storage.prototype.removeItem = function(k) {
        const old = this === store && k === key && store.getItem(key);
        remove.call(this, k);
        if (old) changed(old);
      };
      Storage.prototype.clear = function() {
        const old = this === store && store.getItem(key);
        const pending = this === store && store.getItem(receipt);
        clear.call(this);
        if (pending) set.call(store, receipt, pending);
        if (old) changed(old);
      };
      function snapshot() {
        const value = store.getItem(key);
        if (value) return {kind:'token',value};
        const tag = store.getItem(receipt);
        if (tag) return {kind:'removed',tag};
        return {kind:'empty'};
      }
      bridge.snapshot = snapshot;
      if (platform === 'ios') {
        window.addEventListener('pageshow', notify);
        window.addEventListener('storage', event => {
          if (event.key === key || event.key === receipt || event.key === null) notify();
        });
      }
    }
    bridge.stamp = stamp;
    if (platform === 'ios') window.LikeAppNative = {platform, lang:language, token:store.getItem(key) || ''};
    const result = bridge.snapshot();
    if (result.kind === 'token' || (result.kind === 'removed' && result.tag === stamp)) return result;
    if (!saved || store.getItem('expo_session')) return {kind:'empty'};
    store.setItem(key, saved);
    if (platform === 'ios') window.LikeAppNative.token = saved;
    return {kind:'restored'};
  } catch (_) {
    // Protected or unavailable storage has no authority to change the native vault.
    return null;
  }
})
