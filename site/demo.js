const audio = document.querySelector("#sample");
const play = document.querySelector("#play");
const seek = document.querySelector("#seek");
const language = document.querySelector("#language");
const caption = document.querySelector("#caption");
const time = document.querySelector("#time");
const waveform = document.querySelector("#waveform");
const note = document.querySelector("#demo-note");

const cueStarts = [0, 2.315, 5.611];
const captions = {
  en: [
    "The city sounds different before sunrise.",
    "A train rolls over the bridge, and the street begins to wake.",
    "By the time the coffee is ready, the whole neighborhood is moving.",
  ],
  hi: [
    "सूरज उगने से पहले शहर की आवाज़ कुछ अलग होती है।",
    "एक रेलगाड़ी पुल से गुज़रती है और सड़क जागने लगती है।",
    "कॉफ़ी तैयार होने तक पूरा मोहल्ला चलने-फिरने लगता है।",
  ],
  ne: [
    "सूर्य उदाउनुअघि सहरको आवाज फरक सुनिन्छ।",
    "एउटा रेल पुल हुँदै जान्छ र सडक बिस्तारै जाग्न थाल्छ।",
    "कफी तयार हुँदासम्म पूरै टोलमा चहलपहल सुरु भइसक्छ।",
  ],
  ja: [
    "日の出前、街の音はいつもと違って聞こえます。",
    "列車が橋を渡り、通りが目を覚まし始めます。",
    "コーヒーができる頃には、近所一帯が動き出しています。",
  ],
  ko: [
    "해가 뜨기 전에는 도시의 소리가 다르게 들립니다.",
    "기차가 다리를 건너고 거리가 깨어나기 시작합니다.",
    "커피가 다 내려질 즈음이면 온 동네가 움직이기 시작합니다.",
  ],
  zh: [
    "日出前，城市听起来不太一样。",
    "一列火车驶过桥面，街道开始苏醒。",
    "等咖啡煮好，整个街区已经热闹起来了。",
  ],
};

const bars = waveformLevels().map((level) => {
  const bar = document.createElement("span");
  bar.style.setProperty("--level", `${level}%`);
  return bar;
});
waveform.append(...bars);

function formatTime(seconds) {
  const rounded = Math.floor(seconds);
  return `${Math.floor(rounded / 60)}:${String(rounded % 60).padStart(2, "0")}`;
}

function render() {
  const duration = Number.isFinite(audio.duration) ? audio.duration : 0;
  const elapsed = audio.currentTime;
  const progress = duration > 0 ? elapsed / duration : 0;
  const cue = cueStarts.findLastIndex((start) => start <= elapsed);
  const selected = language.value;
  const line = captions[selected][cue];
  if (caption.lang !== selected) caption.lang = selected;
  if (caption.textContent !== line) caption.textContent = line;
  seek.value = Math.round(progress * Number(seek.max));
  const elapsedLabel = formatTime(elapsed);
  const durationLabel = formatTime(duration);
  seek.setAttribute("aria-valuetext", `${elapsedLabel} of ${durationLabel}`);
  time.textContent = `${elapsedLabel} / ${durationLabel}`;
  const heardBars = Math.floor(progress * bars.length);
  bars.forEach((bar, index) => bar.classList.toggle("heard", index < heardBars));
}

function syncPlayback() {
  const playing = !audio.paused && !audio.ended;
  play.classList.toggle("playing", playing);
  play.setAttribute("aria-label", playing ? "Pause sample" : audio.ended ? "Replay sample" : "Play sample");
  render();
}

function enablePlayback() {
  play.disabled = false;
  seek.disabled = false;
  render();
}

play.addEventListener("click", async () => {
  if (!audio.paused) {
    audio.pause();
    return;
  }
  if (audio.ended) audio.currentTime = 0;
  try {
    await audio.play();
  } catch {
    note.textContent = "The browser could not play the sample recording.";
  }
});

seek.addEventListener("input", () => {
  if (Number.isFinite(audio.duration)) {
    audio.currentTime = Number(seek.value) / Number(seek.max) * audio.duration;
    render();
  }
});

language.addEventListener("change", render);
audio.addEventListener("loadedmetadata", enablePlayback);
audio.addEventListener("timeupdate", render);
for (const event of ["play", "pause", "ended"]) {
  audio.addEventListener(event, syncPlayback);
}
audio.addEventListener("error", () => {
  play.disabled = true;
  seek.disabled = true;
  note.textContent = "The sample recording could not load.";
});

if (audio.readyState >= HTMLMediaElement.HAVE_METADATA) enablePlayback();
render();

// Levels sampled from the bundled recording, displayed left to right.
function waveformLevels() {
  return [
    4, 4, 4, 44, 11, 51, 64, 39, 73, 71, 33, 56, 27, 49, 41, 24,
    49, 37, 46, 54, 34, 25, 15, 11, 6, 4, 4, 4, 37, 20, 70, 70,
    68, 79, 69, 63, 66, 46, 40, 48, 54, 38, 19, 14, 15, 52, 48, 17,
    30, 64, 48, 42, 45, 54, 40, 37, 58, 36, 15, 12, 6, 4, 72, 64,
    54, 77, 75, 69, 42, 92, 24, 44, 23, 45, 31, 42, 31, 14, 57, 39,
    76, 66, 56, 62, 50, 57, 66, 49, 32, 56, 46, 19, 20, 15,
  ];
}
