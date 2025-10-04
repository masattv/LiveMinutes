export function apiBase() {
  return process.env.NEXT_PUBLIC_API_BASE || "ws://localhost:8000";
}
export function hostWs(room: string, pin: string) {
  return new WebSocket(`${apiBase().replace(/^http/, "ws")}/ws/host?room=${room}&pin=${pin}`);
}
export function viewWs(room: string) {
  return new WebSocket(`${apiBase().replace(/^http/, "ws")}/ws/view?room=${room}`);
}
