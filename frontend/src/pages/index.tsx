import { useState } from "react";
import Image from "next/image";

export default function Home() {
  const [creating, setCreating] = useState(false);
  const [room, setRoom] = useState<string| null>(null);
  const [pin, setPin] = useState<string| null>(null);

  async function createRoom() {
    setCreating(true);
    const res = await fetch(process.env.NEXT_PUBLIC_API_HTTP || "http://localhost:8000/rooms", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ retention_days: 7, save_audio: false })
    });
    const data = await res.json();
    setRoom(data.room_id); setPin(data.pin);
    setCreating(false);
  }

  return (
    <div className="container">
      <div className="card">
        <div className="hero">
          <Image src="/logo.png" alt="LiveMinutes" width={64} height={64} />
          <div>
            <h1 style={{margin:0}}>LiveMinutes</h1>
            <p style={{marginTop:6}}>話した瞬間、共有が始まる。</p>
          </div>
        </div>
        <p>会議室のスマホ1台で集音し、参加者は各自スマホで字幕と要約をライブ閲覧できます。</p>
        <button className="button" onClick={createRoom} disabled={creating}>
          {creating ? "作成中..." : "ホストとして開始（ルーム作成）"}
        </button>
      </div>
      {room && pin && (
        <div className="card">
          <h3>ルームが作成されました</h3>
          <div>Room ID: <b>{room}</b></div>
          <div>PIN: <b>{pin}</b></div>
          <div style={{display:'flex', gap:8, marginTop:12}}>
            <a className="button" href={`/host/${room}?pin=${pin}`}>ホスト画面へ</a>
            <a className="button" href={`/view/${room}`}>ビューア画面へ</a>
          </div>
        </div>
      )}
      <div className="card" style={{fontSize:12}}>
        <div>API HTTP: {(process.env.NEXT_PUBLIC_API_HTTP || "http://localhost:8000")}</div>
        <div>API WS: {(process.env.NEXT_PUBLIC_API_BASE || "ws://localhost:8000")}</div>
      </div>
    </div>
  );
}
