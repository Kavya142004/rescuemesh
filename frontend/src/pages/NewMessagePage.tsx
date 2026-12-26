import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Marked } from "../components/Marked";
import { TownMap } from "../components/TownMap";
import {
  Button,
  Card,
  Checkbox,
  FormError,
  PageHeader,
  QueryState,
  Select,
  Textarea,
} from "../components/ui";
import { api } from "../lib/api";
import { useDebounce } from "../lib/hooks";
import {
  summarize,
  priorities,
  size,
  type MessageDetail,
  type Reading,
} from "../lib/mesh";
import { useNetwork } from "../lib/useNetwork";

const LIMIT = 200;

function Understood({ text, inDanger }: { text: string; inDanger: boolean }) {
  const written = useDebounce(text.trim(), 400);
  const isOk = written.length >= 3 && size(written) <= LIMIT;
  const { data } = useQuery({
    queryKey: ["read", written],
    queryFn: () =>
      api.post<Reading & { reasons: string[] }>("/messages/read", {
        text: written,
      }),
    enabled: isOk,
    placeholderData: (previous) => previous,
  });
  if (!isOk || !data) return null;
  return (
    <div aria-live="polite" className="rounded-control bg-hover px-4 py-3">
      <p>
        <Marked text={written} words={data.reasons} />
      </p>
      <p className="mt-2 text-sm">
        Urgency:{" "}
        <b>{priorities[inDanger ? 1 : data.priority].label.toLowerCase()}</b>
        {summarize(data) && `. Understood: ${summarize(data)}`}
      </p>
    </div>
  );
}

export function NewMessagePage() {
  const navigate = useNavigate();
  const queries = useQueryClient();
  const [params] = useSearchParams();
  const network = useNetwork(true);
  const [station, setStation] = useState(params.get("station") ?? "");
  const [text, setText] = useState("");
  const [inDanger, setInDanger] = useState(false);
  const left = LIMIT - size(text);
  const send = useMutation({
    mutationFn: () =>
      api.post<MessageDetail>("/messages", {
        station_id: Number(station),
        text: text.trim(),
        in_danger: inDanger,
      }),
    onSuccess: (message) => {
      void queries.invalidateQueries({ queryKey: ["messages"] });
      navigate(`/app/messages/${message.id}`);
    },
  });

  return (
    <>
      <PageHeader title="Write a message" />
      <QueryState query={network}>
        {({ stations, links }) => {
          const here = stations.find((s) => String(s.id) === station);
          return (
            <div className="grid items-start gap-5 lg:grid-cols-[1fr_1.5fr] *:min-w-0">
              <Card>
                <form
                  className="space-y-5"
                  onSubmit={(event) => {
                    event.preventDefault();
                    send.mutate();
                  }}
                >
                  <Select
                    label="Which station is near you?"
                    required
                    value={station}
                    onChange={(event) => setStation(event.target.value)}
                    options={[
                      { value: "", label: "Choose here or on the map" },
                      ...stations
                        .filter((s) => !s.is_center)
                        .map((s) => ({ value: String(s.id), label: s.name })),
                    ]}
                  />
                  <Textarea
                    label="What do you need?"
                    hint={
                      left < 0
                        ? `${-left} bytes too long for a radio packet`
                        : "How many people? What happened? Short is better."
                    }
                    rows={4}
                    required
                    minLength={3}
                    value={text}
                    onChange={(event) => setText(event.target.value)}
                  />
                  <Checkbox
                    label="A life is in danger"
                    hint="Then the message goes before all others."
                    checked={inDanger}
                    onChange={(event) => setInDanger(event.target.checked)}
                  />
                  <Understood text={text} inDanger={inDanger} />
                  <FormError>{send.error?.message}</FormError>
                  <Button
                    type="submit"
                    loading={send.isPending}
                    disabled={left < 0}
                  >
                    Send
                  </Button>
                  {here && !here.is_on && (
                    <p className="text-sm text-muted">
                      {here.name} has no power. The message will be sent when
                      the station is back.
                    </p>
                  )}
                </form>
              </Card>
              <div className="overflow-hidden rounded-card border border-line">
                <TownMap
                  stations={stations}
                  links={links}
                  way={here?.way}
                  selected={here?.id}
                  onSelect={(id) =>
                    !stations.find((s) => s.id === id)?.is_center &&
                    setStation(String(id))
                  }
                />
              </div>
            </div>
          );
        }}
      </QueryState>
    </>
  );
}
