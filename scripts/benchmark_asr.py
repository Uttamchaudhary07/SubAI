#!/usr/bin/env python3
"""Benchmark installed ASR models.

Usage:
  python scripts/benchmark_asr.py sample.wav --models tiny base small
"""
from __future__ import annotations

import argparse
import time

import numpy as np
import av

from subtitle_ai.asr.backend import create_asr


def load_audio(path: str, rate: int = 16000) -> np.ndarray:
    container = av.open(path)
    stream = next(s for s in container.streams.audio)
    resampler = av.audio.resampler.AudioResampler(
        format="flt", layout="mono", rate=rate
    )
    chunks = []
    for frame in container.decode(stream):
        out = resampler.resample(frame)
        if not isinstance(out, list):
            out = [out]
        for f in out:
            chunks.append(f.to_ndarray().reshape(-1).astype(np.float32))
    tail = resampler.resample(None)
    if tail:
        if not isinstance(tail, list):
            tail = [tail]
        for f in tail:
            chunks.append(f.to_ndarray().reshape(-1).astype(np.float32))
    return np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("audio")
    parser.add_argument("--models", nargs="+", default=["tiny", "base", "small"])
    parser.add_argument("--window", type=float, default=1.8)
    parser.add_argument("--stride", type=float, default=0.6)
    args = parser.parse_args()

    audio = load_audio(args.audio)
    duration = len(audio) / 16000.0

    print(f"Audio duration: {duration:.2f}s")
    print(f"Rolling window: {args.window:.2f}s / stride: {args.stride:.2f}s")
    print()
    print(f"{'model':<12}{'startup_ms':>14}{'decode_ms':>14}{'RTF':>10}{'text':>30}")
    print("-" * 82)

    for model_name in args.models:
        start = time.perf_counter()
        engine = create_asr(model_name, "auto", "int8", 2)
        startup_ms = (time.perf_counter() - start) * 1000

        engine.warmup()
        window = max(16000, int(args.window * 16000))
        stride = max(8000, int(args.stride * 16000))
        positions = list(range(0, max(1, len(audio) - window + 1), stride))[:6]
        if not positions:
            positions = [0]

        decode_start = time.perf_counter()
        last = None
        for pos in positions:
            chunk = audio[pos:pos + window]
            if len(chunk) < 8000:
                continue
            last = engine.transcribe(chunk, "auto", "original")
        decode_ms = (time.perf_counter() - decode_start) * 1000
        processed = len(positions) * args.window
        rtf = (decode_ms / 1000) / max(processed, 0.001)
        preview = (last.text if last else "").replace("\n", " ")[:28]

        print(
            f"{model_name:<12}{startup_ms:>14.0f}{decode_ms:>14.0f}"
            f"{rtf:>10.2f}{preview:>30}"
        )
        engine.close()


if __name__ == "__main__":
    main()
