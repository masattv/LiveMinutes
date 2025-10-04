import { useRouter } from "next/router";
import { useEffect, useState } from "react";
import { viewWs } from "../../lib/ws";

type SubEvent = { type: "subtitle_event"; seq: number; text: string; is_final: boolean; ts: number };
type SumEvent = { type: "summary_event"; mode: "mini"|"para"|"final"; text: string; ts: number };

export default function ViewRoom() {
  const router = useRouter();
  const { room } = router.query as { room: string };
  const [wsReady, setWsReady] = useState(false);
  const [subs, setSubs] = useState<SubEvent[]>([]);
  const [mini, setMini] = useState<string>("");
  const [para, setPara] = useState<string>("");

  useEffect(() => {
    if (!room) return;
    const s = viewWs(room);
    s.onopen = () => setWsReady(true);
    s.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (data.type === "subtitle_event") {
          setSubs((prev) => {
            const idx = prev.findIndex(p => p.seq === data.seq);
            if (idx >= 0) { const next = [...prev]; next[idx] = data; return next; }
            return [...prev, data].slice(-200);
          });
        } else if (data.type === "summary_event") {
          if (data.mode === "mini") setMini(data.text);
          if (data.mode === "para") setPara(data.text);
        }
      } catch {}
    };
    s.onclose = () => setWsReady(false);
  }, [room]);

  return (
    <div className="container">
      <h2>ビューア - Room {room} {wsReady ? <span className="badge">LIVE</span> : <span className="badge">OFF</span>}</h2>
      <div className="card">
        <h3>字幕</h3>
        <div style={{maxHeight: '50vh', overflowY: 'auto'}}>
          {subs.map(s => (
            <div key={s.seq} className={`subtitle ${s.is_final ? "final":"interim"}`}>{s.text}</div>
          ))}
        </div>
      </div>
      <div className="card">
        <h3>要約</h3>
        <div><strong>ミニ：</strong> {mini || "..."}</div>
        <div style={{marginTop:8}}><strong>段落：</strong> {para || "..."}</div>
      </div>
    </div>
  );
}
