class DiscussionPCM extends AudioWorkletProcessor {
  targetRate = 16000;
  phase = 0;
  sum = 0;
  count = 0;
  block = new Float32Array(1024);
  offset = 0;

  process(inputs) {
    const channel = inputs[0]?.[0];
    if (!channel) return true;
    for (const value of channel) {
      this.sum += value;
      this.count++;
      this.phase += this.targetRate;
      if (this.phase < sampleRate) continue;
      this.phase -= sampleRate;
      this.block[this.offset++] = this.sum / this.count;
      this.sum = this.count = 0;
      if (this.offset !== this.block.length) continue;
      this.port.postMessage(this.block, [this.block.buffer]);
      this.block = new Float32Array(1024);
      this.offset = 0;
    }
    return true;
  }
}

registerProcessor("discussion-pcm", DiscussionPCM);
