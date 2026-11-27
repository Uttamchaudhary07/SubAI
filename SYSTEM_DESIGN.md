# System Design (SYSTEM_DESIGN.md)

## Subtitle AI Mac v3.0

---

## 1. Core Data Structures & Memory Layout

### 1.1 Fixed-Capacity RingBuffer (`RingBuffer`)
To maintain zero dynamic allocations on the real-time processing path, the pipeline uses a contiguous 1D float32 ring buffer:

```python
class RingBuffer:
    def __init__(self, capacity: int):
        self.capacity = int(capacity)
        self.data = np.zeros(self.capacity, dtype=np.float32)
        self.write = 0
        self.size = 0
```

- **Capacity**: Scaled to `max(stream_max_ms, sample_rate)` (~72,000 float32 elements = 288 KB RAM).
- **Access Complexity**: `append()` is $O(N)$ contiguous block copy; `tail(N)` is $O(N)$ contiguous slice or concatenation.
- **Thread Safety**: Single-owner access by the pipeline worker thread. No mutex lock is acquired.

---

## 2. Audio Processing & Normalization Pipeline

### 2.1 Gain Normalization
Quiet virtual audio (common on macOS virtual drivers) is gently normalized into the Whisper optimal dynamic range:

$$\text{RMS} = \sqrt{\frac{1}{N} \sum_{i=1}^{N} x_i^2 + 10^{-12}}$$

- If $0.007 \le \text{RMS} < 0.03$: Apply gentle gain boost:
  $$\text{gain} = \min\left(3.0, \frac{0.025}{\max(\text{RMS}, 10^{-6})}\right)$$
  $$x = \text{clip}(x \cdot \text{gain}, -1.0, 1.0)$$
- If $\text{RMS} < 0.007$: Unchanged (prevents amplifying near-silent room hiss or fan noise into hallucinations).

---

## 3. Triple-Filter Hallucination Suppression

```mermaid
flowchart TD
    A[Raw ASR Output from Whisper] --> B{no_speech_prob > 0.55?}
    B -- Yes --> C[Drop Audio / Status: Listening]
    B -- No --> D{avg_logprob < -1.15?}
    D -- Yes --> C
    D -- No --> E{compression_ratio > 2.4?}
    E -- Yes --> C
    E -- No --> F{_is_hallucination blocklist?}
    F -- Yes --> C
    F -- No --> G{Degenerate Repetition Regex?}
    G -- Yes --> C
    G -- No --> H[Emit Valid Subtitle to Overlay]
```

1. **Acoustic Noise Gate**: `no_speech_probability > 0.55` drops segments where Whisper detects silence.
2. **Confidence Gate**: `avg_logprob < -1.15` drops unconfident hallucinations generated from background static.
3. **Repetition Loop Detector**: `compression_ratio > 2.4` and regular expression `(.{1,4}?)\1{3,}` instantly drop repetitive character or syllable loops (e.g. `la la la la`, `aaaa`, `വിവിവിവി`).
4. **YouTube Filler Blocklist**: Exact-match elimination of phrases like `"Please subscribe"`, `"Thank you for watching"`, `"[music]"`.

---

## 4. Hypothesis Stabilization & Overlap Merging

Live streaming audio chunks overlap by 2.0–3.0 seconds. To prevent word stuttering:
- **CJK Mode** ($>30\%$ CJK characters in transcript): Direct replacement. CJK scripts have no spaces; character overlap splitting causes corrupted Kanji/Kana fragments.
- **Latin / Space-Delimited Mode**: Evaluates largest suffix-prefix overlap:
  $$\text{overlap} = \max_{k} \left\{ \text{previous}[-k:] == \text{current}[:k] \right\}$$
  $$\text{merged} = \text{previous} + \text{current}[\text{overlap}:]$$

---

## 5. macOS AppKit Spaces Integration

```mermaid
flowchart LR
    subgraph PySide6 QWidget
        W1[SubtitleOverlay]
    end

    subgraph Cocoa AppKit
        NS1[NSWindow]
        NS2[NSWindowStyleMaskNonactivatingPanel]
        NS3[NSWindowCollectionBehaviorCanJoinAllSpaces]
        NS4[NSWindowCollectionBehaviorFullScreenAuxiliary]
        NS5[NSFloatingWindowLevel]
    end

    W1 -->|winId| NS1
    NS1 --> NS2
    NS1 --> NS3
    NS1 --> NS4
    NS1 --> NS5
```

- **Non-Activating**: The panel accepts no mouse clicks or keyboard focus unless explicitly dragged.
- **All Spaces**: Displayed on every virtual desktop Space and over fullscreen applications.
- **Idempotent Configuration**: `configure_spaces()` executes only once after window creation (`_spaces_configured = True`), preventing CPU lag on subtitle updates.
