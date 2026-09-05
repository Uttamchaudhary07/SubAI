class SubtitleAIPCMProcessor extends AudioWorkletProcessor {
  constructor() {
    super();
    this.pending = [];
    this.ratio = sampleRate / 16000;
    this.targetSamples = 320;
  }

  process(inputs, outputs) {
    const input = inputs[0];
    const output = outputs[0];
    if (!input || !input.length) return true;
    const mono = input[0];
    if (!mono) return true;

    // Preserve local playback while copying mono samples for ASR.
    for (let c = 0; c < output.length; c++) output[c].set(input[Math.min(c, input.length - 1)] || mono);

    for (let i = 0; i < mono.length; i++) this.pending.push(mono[i]);
    const take = Math.floor(this.pending.length / this.ratio);
    if (take >= this.targetSamples) {
      const out = new Float32Array(take);
      for (let i = 0; i < take; i++) {
        const src = Math.min(this.pending.length - 1, Math.floor(i * this.ratio));
        out[i] = this.pending[src];
      }
      const keepFrom = Math.min(this.pending.length, Math.floor(take * this.ratio));
      this.pending = this.pending.slice(keepFrom);
      this.port.postMessage(out.buffer, [out.buffer]);
    }
    return true;
  }
}
registerProcessor('subtitle-ai-pcm', SubtitleAIPCMProcessor);
