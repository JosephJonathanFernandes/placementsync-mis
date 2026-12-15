/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE_URL?: string;
  /** Full WebSocket origin, e.g. wss://placementsync.example.com */
  readonly VITE_WS_URL?: string;
  /** Backend host used for the socket during `vite dev` */
  readonly VITE_DEV_API_HOST?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
