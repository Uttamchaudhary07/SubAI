# AI Agent Engineering Workflow (AI_WORKFLOW.md)

## Subtitle AI Mac v3.0

---

## 1. Operating Protocol for Autonomous Agents

When performing maintenance, bug fixes, or enhancements on **Subtitle AI Mac v3.0**, AI assistants and autonomous coding agents must strictly adhere to this standardized workflow:

```mermaid
flowchart TD
    A[Inspect Code & Context] --> B[Reproduce Issue via Test Script]
    B --> C[Analyze Root Cause in Subsystem]
    C --> D[Apply Minimal Targeted Edit]
    D --> E[Execute pytest Suite: 102 Tests]
    E -->|Failures Encountered| D
    E -->|102 Tests Passed| F[Live Audio Verification]
    F --> G[Update Documentation & Logs]
```

---

## 2. Inviolable Guardrails

1. **Do Not Touch CoreAudio / macOS Spaces**:
   - `src/subtitle_ai/platform/macos_spaces.py` and the AppKit integration have been rigorously validated. Do not alter Cocoa window levels or collection behaviors without explicit instruction.
2. **Never Break Test Suite Contract**:
   - The test suite contains 102 automated tests. A turn is **never** complete if any test fails.
3. **No File-Based Subtitle Logging**:
   - The user has explicitly mandated that subtitles must not be written to disk log files. All subtitle streaming is in-memory via Qt signals and IPC sockets.
4. **No Network Dependency for Core ASR**:
   - The core recognition pipeline must remain 100% on-device and offline. Do not introduce cloud transcription API dependencies.

---

## 3. Pre-Turn Completion Verification Checklist

Before reporting completion to the user, the agent must run:

```bash
cd ~/learn/Learning/Subtitle-AI-Mac-v3.0-new && .venv/bin/pytest -q
```

And verify:
- [x] Output ends with: `102 passed in X.XXs`.
- [x] Memory leaks / unbounded queue growth are guarded against.
- [x] Hallucination blocklist and repetition loop detection are operational.
- [x] All 27 Markdown project documents remain updated and accurate.
