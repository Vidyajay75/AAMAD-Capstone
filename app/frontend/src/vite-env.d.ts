/// <reference types="vite/client" />

interface Window {
  __mscsStandIn?: {
    armFailure: (kind: string | null) => void;
    resetStandIn: () => void;
  };
}
