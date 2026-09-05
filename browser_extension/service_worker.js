const NATIVE_HOST = 'com.subtitle_ai.v3';
let nativePort = null;
let connectedTabId = null;

function connectNative() {
  if (nativePort) return nativePort;
  try {
    nativePort = chrome.runtime.connectNative(NATIVE_HOST);
    nativePort.onMessage.addListener((msg) => {
      if (connectedTabId == null || !msg) return;
      chrome.tabs.sendMessage(connectedTabId, msg).catch(() => {});
    });
    nativePort.onDisconnect.addListener(() => { nativePort = null; });
    nativePort.postMessage({ type: 'hello', extension: 'subtitle-ai-bridge', protocol: 1 });
  } catch (e) {
    nativePort = null;
  }
  return nativePort;
}

function sendNative(message) {
  const port = connectNative();
  if (!port) return false;
  try { port.postMessage(message); return true; } catch (_) { nativePort = null; return false; }
}

async function ensureOffscreen() {
  const contexts = await chrome.runtime.getContexts({ contextTypes: ['OFFSCREEN_DOCUMENT'] });
  if (contexts.length) return;
  await chrome.offscreen.createDocument({
    url: 'offscreen.html',
    reasons: ['USER_MEDIA'],
    justification: 'Capture the active tab audio and send low-latency PCM to the local Subtitle AI engine.'
  });
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!message) return;
  if (message.type === 'playback.state') {
    connectedTabId = sender.tab?.id ?? connectedTabId;
    sendNative(message);
    return;
  }

  if (message.type === 'start-tab-audio') {
    (async () => {
      try {
        connectedTabId = sender.tab?.id ?? (await chrome.tabs.query({active: true, currentWindow: true}))[0]?.id;
        if (connectedTabId == null) throw new Error('No active tab');
        const streamId = await chrome.tabCapture.getMediaStreamId({ targetTabId: connectedTabId });
        await ensureOffscreen();
        await chrome.runtime.sendMessage({ type: 'offscreen.start', streamId });
        sendNative({ type: 'audio.mode', mode: 'browser_tab' });
        sendNative({ type: 'capabilities', can_read_playback_state: true, can_control_playback: true, can_capture_tab_audio: true, can_prefetch_media: false, source: 'browser_tab' });
        sendResponse({ ok: true });
      } catch (e) {
        sendResponse({ ok: false, error: String(e) });
      }
    })();
    return true;
  }

  if (message.type === 'stop-tab-audio') {
    chrome.runtime.sendMessage({ type: 'offscreen.stop' }).catch(() => {});
    sendNative({ type: 'audio.mode', mode: 'system' });
    sendNative({ type: 'capabilities', can_read_playback_state: true, can_control_playback: true, can_capture_tab_audio: false, can_prefetch_media: false, source: 'browser' });
    sendResponse({ ok: true });
    return true;
  }
});

chrome.tabs.onRemoved.addListener((tabId) => {
  if (tabId === connectedTabId) connectedTabId = null;
});
