import type { DeskObservation } from "../deskVisionResult";

export function mountStation(
  root: ShadowRoot,
  options: {
    loadLayout: () => Promise<unknown>;
    analyzeFrame: (
      payload: Record<string, unknown>,
    ) => Promise<DeskObservation>;
    sampleUrl: string;
    checkLayout: (layout: Record<string, unknown>) => Promise<unknown>;
    labels: { cameraOn: string; cameraOff: string };
    onError: (message: string) => void;
    onObservation: (frame: DeskObservation | null, source?: string) => void;
  },
): () => void;
