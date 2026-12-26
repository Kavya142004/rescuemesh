import type { CSSProperties } from "react";
import type { Link, Place } from "../lib/mesh";

const WIDTH = 1640; // metres
const HEIGHT = 1060;
const RIVER =
  "M520 -20C470 140 575 240 560 360S650 560 625 690 555 900 600 1080";
const HILLS = [
  { x: 150, y: 480, size: 260 },
  { x: 1420, y: 110, size: 170 },
  { x: 1240, y: 1010, size: 190 },
];

/** A closed line around a hill, not perfectly round. */
function contour(x: number, y: number, radius: number) {
  const points = Array.from({ length: 40 }, (_, i) => {
    const angle = (i / 40) * 2 * Math.PI;
    const r =
      radius *
      (1 + 0.14 * Math.sin(3 * angle + x) + 0.07 * Math.sin(5 * angle + y));
    return `${(x + 1.25 * r * Math.cos(angle)).toFixed(0)} ${(y + r * Math.sin(angle)).toFixed(0)}`;
  });
  return `M${points.join("L")}Z`;
}

type Props = {
  stations: (Place & { is_on: boolean; battery?: number })[];
  links: Link[];
  hops?: { id: string; a: number; b: number; receipt: boolean }[];
  way?: number[] | null; // drawn in the signal color
  selected?: number | null;
  onSelect?: (id: number) => void;
};

export function TownMap({
  stations,
  links,
  hops = [],
  way,
  selected,
  onSelect,
}: Props) {
  const place = Object.fromEntries(stations.map((s) => [s.id, s]));
  const line = (a: number, b: number) => ({
    x1: place[a].x,
    y1: place[a].y,
    x2: place[b].x,
    y2: place[b].y,
  });
  const steps = (way ?? []).slice(1).map((to, i) => [way![i], to]);

  return (
    // On a phone the map can be moved sideways, otherwise nobody could read the names
    <div className="overflow-x-auto">
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="group"
        aria-label="Map of the stations"
        className="block w-full min-w-160 select-none"
      >
        <rect width={WIDTH} height={HEIGHT} fill="var(--map-ground)" />
        <g fill="none" stroke="var(--map-height)" strokeWidth="2" opacity="0.6">
          {HILLS.flatMap(({ x, y, size }) =>
            [1, 0.78, 0.56, 0.34].map((part) => (
              <path key={`${x}-${part}`} d={contour(x, y, size * part)} />
            )),
          )}
        </g>
        <path
          d={RIVER}
          fill="none"
          stroke="var(--map-water)"
          strokeWidth="58"
        />
        <g stroke="var(--map-link)">
          {links.map(({ a, b, cost }) => (
            // A thin line is a bad link: many packets get lost and are sent again
            <line
              key={`${a}-${b}`}
              {...line(a, b)}
              strokeWidth={cost < 14 ? 5 : 3}
              strokeDasharray={cost < 20 ? undefined : "10 10"}
              opacity={cost < 14 ? 0.5 : 0.35}
            />
          ))}
        </g>
        <g stroke="var(--signal)" strokeWidth="11" strokeLinecap="round">
          {steps.map(([a, b]) => (
            <line key={`${a}-${b}`} {...line(a, b)} />
          ))}
        </g>
        {hops.map((hop) => (
          <circle
            key={hop.id}
            r={hop.receipt ? 10 : 17}
            fill={hop.receipt ? "var(--map-label)" : "var(--signal)"}
            stroke="var(--surface)"
            strokeWidth="5"
            className="hop"
            style={
              {
                "--from-x": `${place[hop.a].x}px`,
                "--from-y": `${place[hop.a].y}px`,
                "--to-x": `${place[hop.b].x}px`,
                "--to-y": `${place[hop.b].y}px`,
              } as CSSProperties
            }
          />
        ))}
        {stations.map((s) => (
          <g
            key={s.id}
            transform={`translate(${s.x} ${s.y})`}
            {...(onSelect && {
              role: "button",
              tabIndex: 0,
              "aria-label": `${s.name}, ${s.is_on ? "on" : "off"}`,
              className: "cursor-pointer",
              onClick: () => onSelect(s.id),
              onKeyDown: (event) =>
                (event.key === "Enter" || event.key === " ") && onSelect(s.id),
            })}
          >
            {selected === s.id && (
              <circle
                r="42"
                fill="none"
                stroke="var(--signal)"
                strokeWidth="6"
              />
            )}
            <circle
              r={s.is_center ? 32 : 25}
              fill={
                s.is_on
                  ? s.is_center
                    ? "var(--signal)"
                    : "var(--map-station)"
                  : "var(--surface)"
              }
              stroke={s.is_on ? "var(--surface)" : "var(--danger)"}
              strokeWidth="5"
            />
            {s.is_on ? (
              <circle r="7" fill="var(--surface)" />
            ) : (
              <path
                d="M-10 -10 10 10M10 -10-10 10"
                stroke="var(--danger)"
                strokeWidth="6"
              />
            )}
            {s.battery !== undefined && s.battery < 50 && (
              // Only weak batteries are shown, they change the ways
              <g transform="translate(30 -46)">
                <rect
                  width="44"
                  height="22"
                  rx="4"
                  fill="var(--surface)"
                  stroke="var(--map-label)"
                  strokeWidth="4"
                />
                <rect
                  x="5"
                  y="5"
                  width={(34 * s.battery) / 100}
                  height="12"
                  fill={s.battery < 20 ? "var(--danger)" : "var(--signal)"}
                />
              </g>
            )}
            <text
              y={s.is_center ? 66 : 58}
              textAnchor="middle"
              fontSize="28"
              fontWeight="600"
              fill="var(--map-label)"
              stroke="var(--map-ground)"
              strokeWidth="7"
              paintOrder="stroke"
            >
              {s.name}
            </text>
          </g>
        ))}
        <g
          transform={`translate(40 ${HEIGHT - 36})`}
          fill="var(--map-label)"
          fontSize="26"
        >
          <path
            d="M0 -10V0H200V-10"
            fill="none"
            stroke="var(--map-label)"
            strokeWidth="4"
          />
          <text x="214" y="4">
            200 m
          </text>
        </g>
      </svg>
    </div>
  );
}
