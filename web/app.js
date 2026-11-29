const feed = document.getElementById("feed");
const input = document.getElementById("input");
const form = document.getElementById("composer");
const orb = document.getElementById("orb");
const orbLabel = document.getElementById("orb-label");
const sys = document.getElementById("sys");
const toolLog = document.getElementById("tool-log");
const speaker = document.getElementById("speaker");
const micStatus = document.getElementById("mic-status");
const viz = document.getElementById("viz");
const vctx = viz.getContext("2d");
const grid = document.getElementById("grid");
const gctx = grid.getContext("2d");

let ws;
let streamingEl = null;
let listening = false;
let wakeActive = false;
let recorder = null;
let wakeRecorder = null;
let wakeStream = null;
let chunks = [];
let autoListen = false;
let wakeArmed = false;
let sttAvailable = false;
let audioCtx;
let analyser;
let freq = new Uint8Array(64);
const WAKE_CHUNK_MS = 3500;
const BUILT_IN_MIC = /(?:built[- ]?in|internal|macbook|imac).*(?:microphone|mic)|(?:microphone|mic).*(?:built[- ]?in|internal)/i;

function chip(id, on) {
  const el = document.getElementById(id);
  el.classList.toggle("on", !!on);
  el.classList.toggle("off", !on);
}

function addMsg(role, text) {
  const wrap = document.createElement("div");
  wrap.className = `msg ${role}`;
  wrap.innerHTML = `<div class="who">${role.toUpperCase()}</div><div class="body"></div>`;
  wrap.querySelector(".body").textContent = text;
  feed.appendChild(wrap);
  feed.scrollTop = feed.scrollHeight;
  return wrap.querySelector(".body");
}

async function refreshStatus() {
  try {
    const r = await fetch("/api/status");
    applyStatus(await r.json());
  } catch (_) {}
}

function connect() {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  ws = new WebSocket(`${proto}://${location.host}/ws`);
  ws.binaryType = "arraybuffer";
  ws.onopen = () => {
    chip("chip-ws", true);
    orbLabel.textContent = "ONLINE";
    refreshStatus();
  };
  ws.onclose = () => {
    chip("chip-ws", false);
    orbLabel.textContent = "RECONNECT";
    if (wakeActive) stopWakeWord();
    setTimeout(connect, 1200);
  };
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    handle(msg);
  };
}

function applyStatus(st) {
  chip("chip-llm", st.llm?.available);
  chip("chip-stt", st.stt?.available);
  sttAvailable = !!st.stt?.available;
  chip("chip-tts", st.tts?.available);
  sys.textContent = [
    `model: ${st.llm?.model || "none"}`,
    `llm: ${st.llm?.available ? "online" : st.llm?.error || "offline"}`,
    `stt: ${st.stt?.available ? "whisper" : "missing model"}`,
    `tts: ${st.tts?.voice || "none"}`,
    `tools: ${st.tools?.length || 0}`,
    `wake words: ${(st.wake_words || []).join(", ") || "none"}`,
  ].join("\n");
}

function handle(msg) {
  if (msg.type === "hello") applyStatus(msg.status);
  if (msg.type === "user") addMsg("user", msg.text);
  if (msg.type === "assistant") {
    streamingEl = null;
    addMsg("jarvis", msg.text);
  }
  if (msg.type === "assistant_delta") {
    if (!streamingEl) streamingEl = addMsg("jarvis", "");
    streamingEl.textContent += msg.text;
    feed.scrollTop = feed.scrollHeight;
  }
  if (msg.type === "assistant_final") {
    if (streamingEl) streamingEl.textContent = msg.text;
    else addMsg("jarvis", msg.text);
    streamingEl = null;
  }
  if (msg.type === "tool") {
    toolLog.textContent = `${msg.status.toUpperCase()}  ${msg.name}\n${JSON.stringify(msg.args || {})}\n${msg.result || ""}`;
    if (msg.status === "done") addMsg("tool", `${msg.name}: ${msg.result}`);
  }
  if (msg.type === "reminder") addMsg("jarvis", msg.text);
  if (msg.type === "error") addMsg("tool", msg.text);
  if (msg.type === "audio") {
    speaker.src = `data:${msg.mime};base64,${msg.data}`;
    speaker.play().catch(() => {});
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text || !ws || ws.readyState !== 1) return;
  ws.send(JSON.stringify({ type: "chat", text, speak: true }));
  input.value = "";
});

async function getBuiltInMicStream() {
  let devices = await navigator.mediaDevices.enumerateDevices();
  let inputs = devices.filter((device) => device.kind === "audioinput");
  if (!inputs.some((device) => device.label)) {
    const permissionStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    permissionStream.getTracks().forEach((track) => track.stop());
    devices = await navigator.mediaDevices.enumerateDevices();
    inputs = devices.filter((device) => device.kind === "audioinput");
  }

  const mic = inputs.find((device) => BUILT_IN_MIC.test(device.label));
  if (!mic) {
    throw new Error("Could not identify the built-in Mac microphone. Check microphone permission and macOS sound settings.");
  }

  micStatus.textContent = `Microphone: ${mic.label}`;
  return navigator.mediaDevices.getUserMedia({
    audio: { deviceId: { exact: mic.deviceId } },
  });
}

async function startListen() {
  if (listening) return;
  if (wakeActive) stopWakeWord();
  listening = true;
  orb.classList.add("hot");
  orbLabel.textContent = "LISTENING";
  let stream;
  try {
    stream = await getBuiltInMicStream();
  } catch (err) {
    listening = false;
    orb.classList.remove("hot");
    orbLabel.textContent = "ONLINE";
    micStatus.textContent = "Built-in Mac microphone unavailable";
    addMsg("tool", `Could not open the built-in Mac microphone: ${err.message || err}`);
    return;
  }
  setupAnalyser(stream);
  chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (e) => {
    if (e.data.size) chunks.push(e.data);
  };
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    orb.classList.remove("hot");
    orbLabel.textContent = "ONLINE";
    listening = false;
    const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
    if (blob.size < 2000) return;
    if (ws && ws.readyState === 1) ws.send(await blob.arrayBuffer());
  };
  recorder.start();
  setTimeout(() => {
    if (listening) stopListen();
  }, 12000);
}

function stopListen() {
  if (recorder && recorder.state === "recording") recorder.stop();
}

async function startWakeWord() {
  if (wakeActive || listening) return;
  if (!sttAvailable) {
    addMsg("tool", "Wake word requires whisper.cpp STT. Run: python3 -m jarvis setup");
    return;
  }
  wakeActive = true;
  chip("chip-wake", true);
  document.getElementById("wake-toggle").textContent = "Armed";
  orbLabel.textContent = "AWAKE";
  orb.classList.add("hot");
  try {
    wakeStream = await getBuiltInMicStream();
    setupAnalyser(wakeStream);
    wakeRecorder = new MediaRecorder(wakeStream);
    wakeRecorder.ondataavailable = (e) => {
      if (!wakeActive) return;
      if (e.data.size < 2000) return;
      checkWakeWord(e.data);
    };
    wakeRecorder.start(WAKE_CHUNK_MS);
  } catch (err) {
    wakeActive = false;
    chip("chip-wake", false);
    orbLabel.textContent = "STANDBY";
    orb.classList.remove("hot");
    addMsg("tool", `Could not access the built-in Mac microphone for wake word: ${err.message || err}`);
  }
}

async function checkWakeWord(blob) {
  const formData = new FormData();
  formData.append("file", blob, "clip.webm");
  try {
    const resp = await fetch("/api/wakeword", { method: "POST", body: formData });
    const result = await resp.json();
    if (result.matched && !listening) {
      orbLabel.textContent = "PICKED UP";
      stopWakeWord(true);
      document.getElementById("wake-toggle").textContent = "Wake";
      wakeArmed = false;
      setTimeout(async () => {
        await startListen();
      }, 200);
    }
  } catch (_) {}
}

function stopWakeWord(skipUI = false) {
  wakeActive = false;
  if (wakeRecorder && wakeRecorder.state === "recording") wakeRecorder.stop();
  if (wakeStream) {
    wakeStream.getTracks().forEach((t) => t.stop());
    wakeStream = null;
  }
  if (!skipUI && !listening) {
    chip("chip-wake", false);
    orbLabel.textContent = "STANDBY";
    orb.classList.remove("hot");
  }
}

function setupAnalyser(stream) {
  audioCtx = audioCtx || new AudioContext();
  const src = audioCtx.createMediaStreamSource(stream);
  analyser = audioCtx.createAnalyser();
  analyser.fftSize = 128;
  src.connect(analyser);
}

orb.addEventListener("mousedown", startListen);
orb.addEventListener("mouseup", stopListen);
orb.addEventListener("mouseleave", stopListen);
orb.addEventListener("touchstart", (e) => { e.preventDefault(); startListen(); });
orb.addEventListener("touchend", stopListen);

window.addEventListener("keydown", (e) => {
  if (e.code === "Space" && document.activeElement !== input) {
    e.preventDefault();
    startListen();
  }
});
window.addEventListener("keyup", (e) => {
  if (e.code === "Space") stopListen();
});

document.getElementById("listen-toggle").addEventListener("click", async () => {
  autoListen = !autoListen;
  document.getElementById("listen-toggle").textContent = autoListen ? "Listening" : "Listen";
  if (autoListen) {
    if (wakeActive) stopWakeWord();
    await startListen();
  }
  else stopListen();
});

document.getElementById("wake-toggle").addEventListener("click", async () => {
  if (wakeArmed) {
    stopWakeWord();
    wakeArmed = false;
    document.getElementById("wake-toggle").textContent = "Wake";
  } else {
    wakeArmed = true;
    await startWakeWord();
  }
});

function drawViz() {
  requestAnimationFrame(drawViz);
  vctx.clearRect(0, 0, viz.width, viz.height);
  let level = 8;
  if (analyser) {
    analyser.getByteFrequencyData(freq);
    level = freq.reduce((a, b) => a + b, 0) / freq.length;
  }
  const cx = viz.width / 2;
  const cy = viz.height / 2;
  vctx.strokeStyle = "rgba(77,232,255,0.85)";
  vctx.beginPath();
  const r = 70 + level * 0.25;
  vctx.arc(cx, cy, r, 0, Math.PI * 2);
  vctx.stroke();
  vctx.beginPath();
  vctx.arc(cx, cy, 36, 0, Math.PI * 2);
  vctx.fillStyle = `rgba(77,232,255,${0.08 + level / 400})`;
  vctx.fill();
}

function resizeGrid() {
  grid.width = innerWidth;
  grid.height = innerHeight;
}
function drawGrid() {
  requestAnimationFrame(drawGrid);
  gctx.clearRect(0, 0, grid.width, grid.height);
  gctx.strokeStyle = "rgba(77,232,255,0.07)";
  const s = 42;
  for (let x = 0; x < grid.width; x += s) {
    gctx.beginPath(); gctx.moveTo(x, 0); gctx.lineTo(x, grid.height); gctx.stroke();
  }
  for (let y = 0; y < grid.height; y += s) {
    gctx.beginPath(); gctx.moveTo(0, y); gctx.lineTo(grid.width, y); gctx.stroke();
  }
}

window.addEventListener("resize", resizeGrid);
resizeGrid();
drawGrid();
drawViz();
connect();
