(() => {
  const state = { video: null, last: null, mediaId: null };

  function chooseVideo() {
    const videos = [...document.querySelectorAll('video')];
    if (!videos.length) return null;
    return videos
      .filter(v => v.readyState >= 1)
      .sort((a, b) => (b.clientWidth * b.clientHeight) - (a.clientWidth * a.clientHeight))[0] || videos[0];
  }

  function snapshot() {
    const v = chooseVideo();
    if (!v) return null;
    state.video = v;
    if (!state.mediaId) state.mediaId = `${location.origin}:${v.currentSrc || location.pathname}`;
    return {
      type: 'playback.state',
      source: 'browser',
      media_id: state.mediaId,
      position: Number(v.currentTime || 0),
      duration: Number.isFinite(v.duration) ? v.duration : null,
      playing: !v.paused && !v.ended,
      playback_rate: Number(v.playbackRate || 1),
      captured_at: performance.timeOrigin / 1000 + performance.now() / 1000,
      fullscreen: !!document.fullscreenElement,
      url: location.href
    };
  }

  function send(msg) {
    try { chrome.runtime.sendMessage(msg); } catch (_) {}
  }

  setInterval(() => {
    const next = snapshot();
    if (!next) return;
    state.last = next;
    send(next);
  }, 150);

  ['play', 'pause', 'seeking', 'seeked', 'ratechange', 'loadedmetadata', 'fullscreenchange'].forEach(evt => {
    document.addEventListener(evt, () => {
      const next = snapshot();
      if (next) send(next);
    }, true);
  });

  chrome.runtime.onMessage.addListener((message) => {
    const v = state.video || chooseVideo();
    if (!v || !message) return;
    if (message.type !== 'playback.command') return;
    if (message.command === 'pause') v.pause();
    else if (message.command === 'resume') v.play().catch(() => {});
    else if (message.command === 'seek' && Number.isFinite(message.position)) v.currentTime = Math.max(0, message.position);
    else if (message.command === 'rate' && Number.isFinite(message.rate)) v.playbackRate = Math.max(0.25, Math.min(4, message.rate));
  });
})();
