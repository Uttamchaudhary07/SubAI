# Glossary of Terms (GLOSSARY.md)

## Subtitle AI Mac v3.0

---

- **ASR (Automatic Speech Recognition)**: Algorithmic conversion of spoken audio waveforms into readable written text (e.g. OpenAI Whisper).
- **VAD (Voice Activity Detection)**: Real-time neural classification of audio to determine whether human speech is present, filtering out silence and background noise.
- **CTranslate2**: A fast inference engine for Transformer models (including Whisper) optimized with INT8/FP16 quantization on CPU and GPU.
- **Faster-Whisper**: A reimplementation of OpenAI's Whisper model utilizing CTranslate2, delivering up to 4× faster execution than standard PyTorch Whisper.
- **BlackHole**: An open-source virtual macOS audio loopback driver that routes application sound output directly into audio input streams.
- **CoreAudio**: The low-level C API and audio hardware abstraction layer powering macOS sound input/output.
- **Multi-Output Device**: A virtual macOS audio aggregate device configured in `Audio MIDI Setup` that routes sound to speakers and virtual BlackHole simultaneously.
- **Drift Correction**: CoreAudio mechanism that resamples secondary audio devices in an aggregate setup to prevent phase drift between different clock sources.
- **Hangover Frames**: A VAD mechanism that maintains an active speech state for several frames after speech energy drops, preventing words from being cut off during brief unvoiced pauses.
- **Greedy Decoding (`beam_size=1`)**: A single-path decoding strategy that chooses the highest probability token at each step, running up to 3× faster than multi-beam search with near-identical streaming accuracy.
- **AppKit (`NSPanel`)**: Apple's native macOS GUI framework, leveraged in Subtitle AI to create non-activating windows that float over all virtual Spaces.
- **CJK**: Chinese, Japanese, and Korean writing systems, which lack standard word-boundary spaces and require specialized hypothesis-merging algorithms.
- **RingBuffer**: A fixed-capacity circular memory buffer that continuously retains the most recent audio samples without requiring dynamic memory reallocations.
- **WordStabilizer**: An algorithm that tracks rolling ASR hypotheses and confirms word stability before committing text to the presentation layer.
