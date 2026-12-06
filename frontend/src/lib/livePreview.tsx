/**
 * Words a step is typing, shown in the canvas map before the step saves them.
 * The canvas forms keep their answers when the user presses "Siguiente";
 * this only lets the map follow the typing, it never writes the draft.
 */

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import type { BlockId } from "./canvasBlocks";

type Live = Partial<Record<BlockId, string[]>>;

const LiveContext = createContext<{ live: Live; setLive: (block: BlockId, words: string[] | null) => void }>({
  live: {},
  setLive: () => {},
});

export function LivePreviewProvider({ children }: { children: ReactNode }) {
  const [live, setState] = useState<Live>({});
  const value = useMemo(
    () => ({
      live,
      setLive: (block: BlockId, words: string[] | null) =>
        setState((prev) => {
          const next = { ...prev };
          if (words === null) delete next[block];
          else next[block] = words;
          return next;
        }),
    }),
    [live],
  );
  return <LiveContext.Provider value={value}>{children}</LiveContext.Provider>;
}

export const useLivePreview = () => useContext(LiveContext).live;

/** Publish the words of `block` while the calling step is mounted. */
export function useLiveWords(block: BlockId, words: (string | undefined)[]) {
  const { setLive } = useContext(LiveContext);
  const key = JSON.stringify(words.map((w) => w ?? ""));
  useEffect(() => {
    setLive(block, JSON.parse(key) as string[]);
  }, [block, key]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => setLive(block, null), [block]); // eslint-disable-line react-hooks/exhaustive-deps
}
