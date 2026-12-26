import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { TownMap } from "../components/TownMap";
import { useToast } from "../components/toast";
import {
  Badge,
  Button,
  buttonClass,
  Card,
  PageHeader,
  QueryState,
} from "../components/ui";
import { api } from "../lib/api";
import { useUser } from "../lib/auth";
import { timeAgo } from "../lib/format";
import type { Network, Station } from "../lib/mesh";
import { useNetwork } from "../lib/useNetwork";
import { deskRoles } from "../navigation";

function Events({ events }: Pick<Network, "events">) {
  if (events.length === 0)
    return <p className="text-muted">Nothing happened yet.</p>;
  return (
    <ul className="space-y-3">
      {events.map((event) => (
        <li key={event.id}>
          <p
            className={
              event.kind === "healed" ? "font-semibold text-accent-ink" : ""
            }
          >
            {event.text}
            {event.seconds !== null && ` after ${event.seconds} seconds`}
          </p>
          <p className="text-sm text-muted">{timeAgo(event.created_at)}</p>
        </li>
      ))}
    </ul>
  );
}

function StationCard({
  station,
  names,
}: {
  station: Station;
  names: Record<number, string>;
}) {
  const isDesk = deskRoles.includes(useUser().role);
  const toast = useToast();
  const queries = useQueryClient();
  const flip = useMutation({
    mutationFn: () =>
      api.post(`/stations/${station.id}/switch`, { on: !station.is_on }),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["network"] }),
    onError: toast.error,
  });
  const charge = useMutation({
    mutationFn: (level: number) =>
      api.post(`/stations/${station.id}/battery`, { level }),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["network"] }),
    onError: toast.error,
  });
  return (
    <Card
      title={station.name}
      action={
        <Badge tone={station.is_on ? "success" : "danger"}>
          {station.is_on ? "On" : "Off"}
        </Badge>
      }
    >
      {!station.is_on ? (
        <p>No power. Messages wait in the phones until the station is back.</p>
      ) : station.is_center ? (
        <p>All messages come here.</p>
      ) : station.way ? (
        <p>
          Way to the center:{" "}
          <b>{station.way.map((id) => names[id]).join(" → ")}</b>
        </p>
      ) : (
        <p>
          No way to the center at the moment. The station keeps its messages.
        </p>
      )}
      {station.waiting > 0 && (
        <p className="mt-2">{station.waiting} messages wait here.</p>
      )}
      {!station.is_center && (
        <p className="mt-2">
          Battery: <b className="tabular-nums">{station.battery}%</b>
          {station.battery < 50 &&
            station.battery > 0 &&
            ". It is weak, so other stations go around it if they can."}
        </p>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        {!station.is_center && (
          <Link
            to={`/app/new?station=${station.id}`}
            className={buttonClass("secondary")}
          >
            Write from here
          </Link>
        )}
        {isDesk && (
          <Button
            variant={station.is_on ? "danger" : "primary"}
            loading={flip.isPending}
            onClick={() => flip.mutate()}
          >
            {station.is_on ? "Cut the power" : "Power on"}
          </Button>
        )}
        {isDesk && !station.is_center && (
          <Button
            variant="secondary"
            loading={charge.isPending}
            onClick={() => charge.mutate(station.battery < 50 ? 100 : 15)}
          >
            {station.battery < 50 ? "New battery" : "Weaken the battery"}
          </Button>
        )}
      </div>
    </Card>
  );
}

export function NetworkPage() {
  const isDesk = deskRoles.includes(useUser().role);
  const network = useNetwork(true);
  const toast = useToast();
  const queries = useQueryClient();
  const [selected, setSelected] = useState<number | null>(null);
  const exercise = useMutation({
    mutationFn: (step: "break" | "repair") => api.post(`/network/${step}`, {}),
    onSuccess: () => queries.invalidateQueries({ queryKey: ["network"] }),
    onError: toast.error,
  });

  return (
    <>
      <PageHeader
        title="Network"
        subtitle="Each point is a running program. It knows only what it hears over the radio."
      >
        {isDesk && (
          <>
            <Button
              disabled={exercise.isPending}
              onClick={() => exercise.mutate("break")}
            >
              Break three stations
            </Button>
            <Button
              variant="secondary"
              disabled={exercise.isPending}
              onClick={() => exercise.mutate("repair")}
            >
              Repair all
            </Button>
          </>
        )}
      </PageHeader>
      <QueryState query={network}>
        {({ stations, links, hops, events }) => {
          const names = Object.fromEntries(stations.map((s) => [s.id, s.name]));
          const station = stations.find((s) => s.id === selected);
          const cutOff = stations.filter((s) => s.is_on && !s.way).length;
          return (
            <div className="grid items-start gap-5 lg:grid-cols-[2.4fr_1fr] *:min-w-0">
              <div className="overflow-hidden rounded-card border border-line bg-surface">
                <TownMap
                  stations={stations}
                  links={links}
                  hops={hops}
                  way={station?.way}
                  selected={selected}
                  onSelect={setSelected}
                />
                <p className="px-4 py-3 text-sm text-muted">
                  {stations.filter((s) => s.is_on).length} of {stations.length}{" "}
                  stations are on
                  {cutOff > 0 && `, ${cutOff} have no way to the center`}. Thin
                  and broken lines are links that lose many packets.
                </p>
              </div>
              <div className="space-y-5">
                {station ? (
                  <StationCard station={station} names={names} />
                ) : (
                  <Card>
                    <p>
                      Choose a station on the map to see its way to the rescue
                      center.
                    </p>
                  </Card>
                )}
                <Card title="What happened">
                  <Events events={events} />
                </Card>
              </div>
            </div>
          );
        }}
      </QueryState>
    </>
  );
}
