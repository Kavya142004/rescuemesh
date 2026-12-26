import { Link } from "react-router-dom";
import { timeAgo } from "../lib/format";
import { describe, summarize, priorities, type Message } from "../lib/mesh";
import { Badge } from "./ui";

export function MessageRow({
  message: m,
  station,
}: {
  message: Message;
  station?: string;
}) {
  const state = describe(m);
  return (
    <Link
      to={`/app/messages/${m.id}`}
      className="flex flex-wrap items-center gap-x-5 gap-y-2 px-5 py-3.5 hover:bg-hover"
    >
      <span className="min-w-60 flex-1">
        <b className="block">{m.text}</b>
        <span className="text-sm text-muted">
          {[station, timeAgo(m.created_at), summarize(m)]
            .filter(Boolean)
            .join(", ")}
        </span>
      </span>
      <span className="flex flex-wrap gap-2">
        <Badge tone={priorities[m.priority].tone}>
          {priorities[m.priority].label}
        </Badge>
        <Badge tone={state.tone}>{state.text}</Badge>
      </span>
    </Link>
  );
}
