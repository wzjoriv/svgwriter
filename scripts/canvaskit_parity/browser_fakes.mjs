// Stand-ins for the browser APIs Node lacks: WebCodecs' VideoEncoder and VideoFrame, ClipboardItem and
// navigator.clipboard. Each frame encodes to the SHA-256 of its pixels, as the desktop stand-in in
// tests/motion/video/web_codecs.py does, so files written through either must be identical.
const AVC_DESCRIPTION = [0x01, 0x61, 0x76, 0x63, 0x43];

class FakeVideoFrame {
    constructor(data, init) {
        this.data = new Uint8Array(data);
        this.init = { ...init };
        this.closed = false;
    }

    close() {
        this.closed = true;
    }
}

class FakeVideoEncoder {
    static async isConfigSupported(config) {
        return { supported: true, config };
    }

    constructor({ output, error }) {
        this.output = output;
        this.error = error;
        this.frames = [];
        this.state = "unconfigured";
        this.encodeQueueSize = 0;
    }

    configure(config) {
        this.config = config;
        this.state = "configured";
    }

    encode(frame, options = {}) {
        if (frame.closed) throw new TypeError("the frame is closed");
        this.frames.push([frame.data.slice(), frame.init, Boolean(options.keyFrame)]);
    }

    async flush() {
        const avc = this.config.codec.startsWith("avc1");
        for (const [index, [data, init, key]] of this.frames.entries()) {
            const payload = new Uint8Array(await crypto.subtle.digest("SHA-256", data));
            const chunk = {
                byteLength: payload.length, type: key || index === 0 ? "key" : "delta",
                timestamp: init.timestamp, duration: init.duration, copyTo: (target) => target.set(payload),
            };
            const metadata = index === 0 && avc
                ? { decoderConfig: { description: new Uint8Array(AVC_DESCRIPTION) } } : undefined;
            this.output(chunk, metadata);
        }
        this.frames = [];
    }

    close() {
        this.state = "closed";
    }
}

class FakeClipboardItem {
    static supports(type) {
        return ["text/plain", "text/html", "image/png", "image/svg+xml"].includes(type);
    }

    constructor(items) {
        this.items = { ...items };
        this.types = Object.keys(this.items);
    }

    async getType(type) {
        const found = await this.items[type];
        return found instanceof Blob ? found : new Blob([found], { type });
    }
}

class FakeClipboard {
    items = [];

    async write(items) {
        this.items = [...items];
    }

    async writeText(text) {
        this.items = [new FakeClipboardItem({ "text/plain": new Blob([text], { type: "text/plain" }) })];
    }

    async read() {
        return this.items;
    }
}

/** Install each stand-in the global scope lacks; the names of those installed. */
export function install() {
    const installed = [];
    for (const [name, value] of [["VideoEncoder", FakeVideoEncoder], ["VideoFrame", FakeVideoFrame],
                                 ["ClipboardItem", FakeClipboardItem]]) {
        if (globalThis[name] === undefined) {
            globalThis[name] = value;
            installed.push(name);
        }
    }
    if (globalThis.navigator?.clipboard === undefined) {
        Object.defineProperty(globalThis.navigator, "clipboard", { value: new FakeClipboard(), configurable: true });
        installed.push("navigator.clipboard");
    }
    return installed;
}
