// Mic in (16 kHz PCM via an AudioWorklet), speaker out (24 kHz PCM from Gemini Live),
// and 1 fps camera frames. Shared by every screen.

const WORKLET = `
class Capture extends AudioWorkletProcessor {
  constructor() { super(); this.t = 0; this.step = sampleRate / 16000; this.out = []; this.sq = 0; this.n = 0; }
  process(inputs) {
    const x = inputs[0][0];
    if (!x) return true;
    for (let i = 0; i < x.length; i++) this.sq += x[i] * x[i];
    this.n += x.length;
    while (this.t < x.length) {
      const i = Math.floor(this.t), f = this.t - i, a = x[i], b = i + 1 < x.length ? x[i + 1] : a;
      this.out.push(a + (b - a) * f);
      this.t += this.step;
    }
    this.t -= x.length;
    if (this.out.length >= 1600) {
      const pcm = new Int16Array(this.out.length);
      for (let i = 0; i < this.out.length; i++) pcm[i] = Math.max(-1, Math.min(1, this.out[i])) * 32767;
      this.port.postMessage({ pcm: pcm.buffer, rms: Math.sqrt(this.sq / Math.max(1, this.n)) }, [pcm.buffer]);
      this.out = []; this.sq = 0; this.n = 0;
    }
    return true;
  }
}
registerProcessor("capture", Capture);`;

export function b64(buf) {
  const bytes = new Uint8Array(buf);
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

export class Player {
  constructor() {
    this.ctx = new AudioContext({ sampleRate: 24000 });
    this.head = 0;
    this.live = new Set();
  }
  async unlock() { if (this.ctx.state !== "running") await this.ctx.resume(); }
  get speaking() { return this.ctx.currentTime < this.head - 0.05; }
  play(b64data, mime) {
    const rate = Number(/rate=(\d+)/.exec(mime || "")?.[1] || 24000);
    const bytes = Uint8Array.from(atob(b64data), (c) => c.charCodeAt(0));
    const pcm = new Int16Array(bytes.buffer, 0, bytes.byteLength >> 1);
    const buf = this.ctx.createBuffer(1, pcm.length, rate);
    const ch = buf.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 32768;
    const src = this.ctx.createBufferSource();
    src.buffer = buf;
    src.connect(this.ctx.destination);
    this.head = Math.max(this.head, this.ctx.currentTime + 0.03);
    src.start(this.head);
    this.head += buf.duration;
    this.live.add(src);
    src.onended = () => this.live.delete(src);
  }
  stop() {
    for (const s of this.live) { try { s.stop(); } catch {} }
    this.live.clear();
    this.head = this.ctx.currentTime;
  }
  /** Resolves when everything queued so far has played. */
  drained() {
    const wait = Math.max(0, (this.head - this.ctx.currentTime) * 1000);
    return new Promise((r) => setTimeout(r, wait + 80));
  }
}

export class Mic {
  constructor(onChunk) { this.onChunk = onChunk; this.stream = null; this.ctx = null; this.muted = false; }
  async start({ video = false, videoEl = null } = {}) {
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      video: video ? { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "environment" } : false,
    });
    if (videoEl && video) { videoEl.srcObject = this.stream; await videoEl.play().catch(() => {}); }
    this.ctx = new AudioContext();
    const url = URL.createObjectURL(new Blob([WORKLET], { type: "application/javascript" }));
    await this.ctx.audioWorklet.addModule(url);
    const node = new AudioWorkletNode(this.ctx, "capture");
    this.ctx.createMediaStreamSource(this.stream).connect(node);
    node.port.onmessage = ({ data }) => { if (!this.muted) this.onChunk(data.pcm, data.rms); };
  }
  stop() {
    this.stream?.getTracks().forEach((t) => t.stop());
    this.ctx?.close().catch(() => {});
    this.stream = null; this.ctx = null;
  }
}

export class FrameGrabber {
  constructor(videoEl, onFrame, everyMs = 1000) {
    this.v = videoEl; this.onFrame = onFrame; this.everyMs = everyMs; this.timer = null;
    this.canvas = document.createElement("canvas");
  }
  start() {
    this.timer = setInterval(() => {
      if (!this.v.videoWidth) return;
      const w = 768, h = Math.round((this.v.videoHeight / this.v.videoWidth) * w);
      this.canvas.width = w; this.canvas.height = h;
      this.canvas.getContext("2d").drawImage(this.v, 0, 0, w, h);
      this.onFrame(this.canvas.toDataURL("image/jpeg", 0.7).split(",")[1]);
    }, this.everyMs);
  }
  stop() { clearInterval(this.timer); this.timer = null; }
}
