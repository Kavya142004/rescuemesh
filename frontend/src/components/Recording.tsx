import { useQuery } from "@tanstack/react-query";
import { Pause, Play } from "lucide-react";
import { useEffect, useState } from "react";
import type { Place } from "../lib/mesh";
import { TownMap } from "./TownMap";

type Frame = {
  on: number[];
  way: number[] | null;
  text: string;
  hops: [number, number, number][];
  links?: [number, number, number][];
};
type RecordingFile = { step: number; stations: Place[]; frames: Frame[] };

/** Plays a recording of the real station programs again and again. */
export function Recording() {
  const { data } = useQuery({
    queryKey: ["recording"],
    queryFn: async (): Promise<RecordingFile> =>
      (await fetch("/recording.json")).json(),
    staleTime: Infinity,
  });
  const [now, setNow] = useState(0);
  const [playing, setPlaying] = useState(
    () => !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches,
  );

  useEffect(() => {
    if (!data || !playing) return;
    const timer = setInterval(
      () => setNow((n) => (n + 1) % data.frames.length),
      data.step * 1000,
    );
    return () => clearInterval(timer);
  }, [data, playing]);

  if (!data)
    return <div className="aspect-[1640/1060] w-full bg-[var(--map-ground)]" />;
  const frame = data.frames[now];
  // Links are only in the file when they changed
  const links =
    data.frames.slice(0, now + 1).findLast((f) => f.links)?.links ?? [];
  const recent = data.frames.slice(Math.max(now - 1, 0), now + 1);
  return (
    <figure className="overflow-hidden rounded-card border border-line bg-surface">
      <TownMap
        stations={data.stations.map((s) => ({
          ...s,
          is_on: frame.on.includes(s.id),
        }))}
        links={links.map(([a, b, cost]) => ({ a, b, cost }))}
        way={frame.way}
        hops={recent.flatMap((f, i) =>
          f.hops.map(([a, b, receipt]) => ({
            id: `${now - recent.length + 1 + i}-${a}-${b}`,
            a,
            b,
            receipt: receipt === 1,
          })),
        )}
      />
      <figcaption className="flex items-center gap-3 px-4 py-2.5">
        <button
          type="button"
          onClick={() => setPlaying(!playing)}
          aria-label={playing ? "Pause" : "Play"}
          className="cursor-pointer rounded-control p-1.5 hover:bg-hover"
        >
          {playing ? <Pause className="size-5" /> : <Play className="size-5" />}
        </button>
        <span className="text-lg font-semibold">{frame.text}</span>
      </figcaption>
    </figure>
  );
}
