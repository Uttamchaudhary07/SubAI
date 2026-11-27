# Error Handling & Fail-Safes (ERROR_HANDLING.md)

## Subtitle AI Mac v3.0

---

## 1. Error Handling Philosophy

Subtitle AI is built around a non-stop, resilient real-time architecture:
1. **Never Crash the GUI**: Audio errors, model timeouts, or network glitches must never crash the main window or leave dangling processes.
2. **Deterministic Auto-Recovery**: If speech recognition or audio capture stalls, the system automatically flushes buffers and resets the pipeline without requiring user restarts.
3. **Graceful Degradation**: If advanced features (e.g. Silero VAD, LibreTranslate) fail, the pipeline falls back gracefully to energy thresholds and passthrough text.

---

## 2. Critical Fail-Safe Mechanisms

### 2.1 macOS Microphone Permission Denial
- **Symptom**: PortAudio error code `-9996` (`paInvalidDevice`) or message containing `"denied"` / `"not permitted"`.
- **Handling**: Caught in `SoundDeviceSource.start()`. Rather than crashing, it raises a structured `RuntimeError` providing explicit instructions for `System Settings → Privacy & Security → Microphone`.

### 2.2 Stall Detection & Auto-Recovery
- **Symptom**: Audio is flowing and speech is seen, but inference hasn't returned in > 3.5 seconds.
- **Handling**:
  ```python
  if self.speech_seen and (now - self.last_inference > 3.5) and self.buffer.size >= self.start_samples:
      log.warning("[STALL DIAGNOSTIC] ASR stall detected. Recovering...")
      self._metric("stalls_recovered", add=1)
      self.last_inference = now
      self._transcribe(self.buffer.tail(self.context_samples))
  ```
  The pipeline logs a diagnostic report and immediately re-triggers transcription on the fresh audio tail.

### 2.3 Safe Model Teardown (`NF-05`)
- **Symptom**: Calling `model.close()` while CTranslate2 native C++ threads are actively executing causes a segmentation fault or native abort.
- **Handling**:
  ```python
  thread_exited = True
  if self.thread and self.thread.is_alive():
      self.thread.join(timeout=5.0)
      if self.thread.is_alive():
          thread_exited = False
  if thread_exited and self.asr:
      self.asr.close()
  ```
  The model is closed **only** if the thread has fully joined, eliminating native segfaults upon application exit.

### 2.4 Queue Overflow Protection
- If `self.q` ever reaches capacity (32 chunks), `push()` pops one stale chunk non-blocking and pushes the new chunk, incrementing `_pending_drops` lock-free. Audio capture never deadlocks.
