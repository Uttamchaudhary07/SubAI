const status = document.getElementById('status');
const activeTab = async () => (await chrome.tabs.query({active: true, currentWindow: true}))[0];

document.getElementById('start').onclick = async () => {
  const tab = await activeTab();
  const response = await chrome.tabs.sendMessage(tab.id, {type:'ping'}).catch(() => ({ok:true}));
  chrome.runtime.sendMessage({type:'start-tab-audio'}).then(r => {
    status.textContent = r?.ok ? 'Tab audio connected. Native ASR is receiving 16 kHz PCM.' : `Capture failed: ${r?.error || 'unknown error'}`;
  });
};

document.getElementById('stop').onclick = () => {
  chrome.runtime.sendMessage({type:'stop-tab-audio'}).then(() => { status.textContent = 'Tab capture stopped. System-audio mode remains available.'; });
};
status.textContent = 'Use Enable tab audio only when you want browser capture. Tor/protected pages may fall back to system audio.';
