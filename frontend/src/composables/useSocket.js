import { io } from "socket.io-client";
import { useInvoiceStore } from "../stores/invoices";
import { useStatsStore }   from "../stores/stats";

const WS_URL = import.meta.env.VITE_WS_URL || "";
let socket   = null;

export function useSocket() {
  if (socket) return socket;

  const WS_PATH = import.meta.env.VITE_WS_PATH || "/socket.io/";
  socket = io(WS_URL, { path: WS_PATH, transports: ["websocket", "polling"] });

  socket.on("connect",    () => console.log("[ws] connected", socket.id));
  socket.on("disconnect", () => console.log("[ws] disconnected"));

  const invoiceStore = useInvoiceStore();
  const statsStore   = useStatsStore();

  // Full snapshot sent on first connect
  socket.on("snapshot", ({ stats, invoices }) => {
    statsStore.set(stats);
    invoiceStore.setAll(invoices);
  });

  // New final decision
  socket.on("invoice:new",  (envelope) => {
    invoiceStore.prepend(envelope);
    statsStore.bump(envelope.decision?.status);
  });

  // Pipeline stage update (operator view)
  socket.on("invoice:stage", (update) => {
    invoiceStore.patchStage(update);
  });

  // Full stats refresh from backend
  socket.on("stats:update", (stats) => {
    statsStore.set(stats);
  });

  return socket;
}
