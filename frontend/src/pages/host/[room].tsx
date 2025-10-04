import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/router";
import { hostWs } from "../../lib/ws";

export default function HostRoom() {
  const router = useRouter();
  const { room } = router.query as { room: string };
  const [pin, setPin] = useState<string>("");
  const [log, setLog] = useState<string[]>([]);
  const [ws, setWs] = useState<WebSocket | null>(null);
  const [recording, setRecording] = useState(false);
  const [useBrowserStt, setUseBrowserStt] = useState(true);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);

  useEffect(() => {
    const url = new URL(location.href);
    const p = url.searchParams.get("pin") || "";
    setPin(p);
  }, []);

  function append(msg: string) {
    setLog((prev) => [msg, ...prev].slice(0, 50));
  }

  function connect() {
    if (!room || !pin) { alert("room/pin"); return; }
    const s = hostWs(room, pin);
    s.onopen = () => append("WS connected");
    s.onclose = () => append("WS closed");
    s.onerror = () => append("WS error");
    setWs(s);
  }

  async function start() {
    if (!ws || ws.readyState !== WebSocket.OPEN) { alert("WS未接続"); return; }
    setRecording(true);
    append("録音開始");

    if (useBrowserStt) {
      const SpeechRecognition = (window as any).webkitSpeechRecognition || (window as any).SpeechRecognition;
      if (!SpeechRecognition) { alert("ブラウザがSpeechRecognitionをサポートしていません"); return; }
      const recog = new SpeechRecognition();
      recog.lang = "ja-JP";
      recog.interimResults = true;
      recog.continuous = true;
      recog.onresult = (e: any) => {
        let finalText = "";
        let interimText = "";
        for (let i = e.resultIndex; i < e.results.length; i++) {
          const res = e.results[i];
          if (res.isFinal) finalText += res[0].transcript;
          else interimText += res[0].transcript;
        }
        if (interimText) {
          ws.send(JSON.stringify({ type: "transcript", text: interimText, final: false, ts: Date.now()/1000 }));
        }
        if (finalText) {
          ws.send(JSON.stringify({ type: "transcript", text: finalText, final: true, ts: Date.now()/1000 }));
        }
      };
      (window as any).__recog = recog;
      recog.start();
    } else {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation:true, noiseSuppression:true, autoGainControl:true }
      });
      const mr = new MediaRecorder(stream, { mimeType: "audio/webm;codecs=opus" });
      mediaRecorderRef.current = mr;
      mr.ondataavailable = async (ev) => {
        if (ev.data && ev.data.size > 0 && ws.readyState === WebSocket.OPEN) {
          const buf = await ev.data.arrayBuffer();
          ws.send(buf);
        }
      };
      mr.start(250);
      append("MediaRecorder start (250ms chunks)");
    }
  }

  function stop() {
    setRecording(false);
    const recog = (window as any).__recog;
    if (recog) { try { recog.stop(); } catch {} }
    if (mediaRecorderRef.current) {
      try { mediaRecorderRef.current.stop(); } catch {}
      mediaRecorderRef.current = null;
    }
    append("録音停止");
  }

  return (
    <div className="container">
      <h2>ホスト画面 - Room {room}</h2>
      <div className="card">
        <div className="row">
          <label>PIN</label>
          <input className="input" value={pin} onChange={e=>setPin(e.target.value)} />
          <button className="button" onClick={connect}>WS接続</button>
        </div>
        <div style={{marginTop:12}}>
          <label><input type="checkbox" checked={useBrowserStt} onChange={e=>setUseBrowserStt(e.target.checked)} /> Browser STT（デモ）を使う</label>
        </div>
        <div className="row" style={{marginTop:12}}>
          {!recording ? <button className="button" onClick={start}>録音開始</button> : <button className="button" onClick={stop}>録音停止</button>}
        </div>
      </div>
      <div className="card">
        <div className="small">ログ</div>
        <pre className="mono" style={{whiteSpace:"pre-wrap"}}>{log.join("\n")}</pre>
      </div>
      <div className="card small">
        <p>※ 実運用は Raw Audio Streaming + サーバASRへ切替推奨（ASR_PROVIDER=deepgram 等）。</p>
      </div>
    </div>
  );
}
