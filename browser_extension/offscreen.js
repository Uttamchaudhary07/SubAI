let ctx = null;
let source = null;
let worklet = null;
let ws = null;

async function start(streamId) {
  stop();
  ws = new WebSocket('ws://127.0.0.1:8765');
  ws.binaryType = 'arraybuffer';
  await new Promise((resolve, reject) => {
    ws.onopen = resolve;
    ws.onerror = () => reject(new Error('Cannot connect to Subtitle AI browser audio server on 127.0.0.1:8765'));
  });

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: { mandatory: { chromeMediaSource: 'tab', chromeMediaSourceId: streamId } },
    video: false
  });

  ctx = new AudioContext();
  await ctx.audioWorklet.addModule(chrome.runtime.getURL('pcm-worklet.js'));
  source = ctx.createMediaStreamSource(stream);
  worklet = new AudioWorkletNode(ctx, 'subtitle-ai-pcm', { numberOfInputs: 1, numberOfOutputs: 1 });
  worklet.port.onmessage = (event) => {
    if (ws && ws.readyState === WebSocket.OPEN) ws.send(event.data);
  };
  // The capture API removes tab audio from the user; route it back to the
  // default destination so enabling Subtitle AI does not mute the video.
  source.connect(worklet).connect(ctx.destination);
  await ctx.resume();
}

function stop() {
  try { worklet?.disconnect(); source?.disconnect(); ctx?.close(); } catch (_) {}
  worklet = null; source = null; ctx = null;
  try { ws?.close(); } catch (_) {}
  ws = null;
}

chrome.runtime.onMessage.addListener((msg) => {
  if (msg?.type === 'offscreen.start') start(msg.streamId).catch(() => stop());
  if (msg?.type === 'offscreen.stop') stop();
});
