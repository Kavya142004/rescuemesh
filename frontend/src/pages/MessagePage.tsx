import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams } from "react-router-dom";
import { Marked } from "../components/Marked";
import { TownMap } from "../components/TownMap";
import { useToast } from "../components/toast";
import {
  Badge,
  Button,
  Card,
  PageHeader,
  QueryState,
  Textarea,
} from "../components/ui";
import { api } from "../lib/api";
import { useUser } from "../lib/auth";
import { formatDateTime } from "../lib/format";
import {
  describe,
  summarize,
  priorities,
  size,
  took,
  type MessageDetail,
} from "../lib/mesh";
import { useNetwork } from "../lib/useNetwork";
import { deskRoles } from "../navigation";

function Detail({ message }: { message: MessageDetail }) {
  const isDesk = deskRoles.includes(useUser().role);
  const toast = useToast();
  const queries = useQueryClient();
  const network = useNetwork();
  const [text, setText] = useState("");
  const names = Object.fromEntries(
    network.data?.stations.map((s) => [s.id, s.name]) ?? [],
  );
  const act = useMutation({
    mutationFn: ({ step, body }: { step: string; body?: object }) =>
      api.post<MessageDetail>(`/messages/${message.id}/${step}`, body),
    onSuccess: (next) => {
      queries.setQueryData(["message", String(message.id)], next);
      void queries.invalidateQueries({ queryKey: ["messages"] });
      setText("");
    },
    onError: toast.error,
  });
  const state = describe(message);

  return (
    <>
      <PageHeader
        title={message.text}
        subtitle={`${message.sender.full_name}, ${names[message.from_id] ?? ""}, ${formatDateTime(message.created_at)}`}
      >
        <Badge tone={priorities[message.priority].tone}>
          {priorities[message.priority].label}
        </Badge>
        <Badge tone={state.tone}>{state.text}</Badge>
      </PageHeader>
      <div className="grid items-start gap-5 lg:grid-cols-[1.5fr_1fr] *:min-w-0">
        <div className="overflow-hidden rounded-card border border-line bg-surface">
          {network.data && (
            <TownMap
              stations={network.data.stations}
              links={[]}
              way={message.way}
            />
          )}
          <p className="px-4 py-3">
            {message.delivered_at ? (
              <>
                Way: <b>{message.way.map((id) => names[id]).join(" → ")}</b>
              </>
            ) : (
              "Still on the way. When a station is lost, the network looks for another way."
            )}
          </p>
        </div>
        <div className="space-y-5">
          <Card title="Delivery">
            <ul className="space-y-2">
              <li>Written at {formatDateTime(message.created_at)}</li>
              {message.delivered_at && (
                <li>
                  Arrived after {took(message.created_at, message.delivered_at)}
                </li>
              )}
              {message.confirmed_at && (
                <li>
                  The receipt was back after{" "}
                  {took(message.created_at, message.confirmed_at)}
                </li>
              )}
              {message.helped_at && (
                <li>Help was sent at {formatDateTime(message.helped_at)}</li>
              )}
            </ul>
            {isDesk && !message.helped_at && (
              <Button
                className="mt-4"
                disabled={act.isPending}
                onClick={() => act.mutate({ step: "helped" })}
              >
                Help was sent
              </Button>
            )}
          </Card>
          <Card title="What the network understood">
            <p className="text-lg">
              <Marked text={message.text} words={message.reasons} />
            </p>
            <p className="mt-3 text-muted">
              {summarize(message)
                ? `Understood: ${summarize(message)}. The marked words were the reason.`
                : "It found no need in this message. Please read it yourself."}
            </p>
          </Card>
          <Card title="Answers">
            {message.answers.length === 0 && (
              <p className="text-muted">No answer yet.</p>
            )}
            <ul className="space-y-4">
              {message.answers.map((answer) => (
                <li key={answer.id} className="border-l-4 border-accent pl-4">
                  <p>{answer.text}</p>
                  <p className="text-sm text-muted">
                    {answer.sender.full_name},{" "}
                    {answer.delivered_at
                      ? `arrived after ${took(answer.created_at, answer.delivered_at)}`
                      : "on the way"}
                  </p>
                </li>
              ))}
            </ul>
            {isDesk && message.delivered_at && (
              <form
                className="mt-5 space-y-4"
                onSubmit={(event) => {
                  event.preventDefault();
                  act.mutate({ step: "answers", body: { text } });
                }}
              >
                <Textarea
                  label="Your answer"
                  rows={2}
                  required
                  minLength={3}
                  value={text}
                  onChange={(event) => setText(event.target.value)}
                />
                <Button
                  type="submit"
                  variant="secondary"
                  loading={act.isPending}
                  disabled={size(text) > 200}
                >
                  Send over the network
                </Button>
              </form>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}

export function MessagePage() {
  const { id } = useParams();
  const message = useQuery({
    queryKey: ["message", id],
    queryFn: () => api.get<MessageDetail>(`/messages/${id}`),
    refetchInterval: 1500,
  });
  return (
    <QueryState query={message}>
      {(m) => <Detail key={m.id} message={m} />}
    </QueryState>
  );
}
