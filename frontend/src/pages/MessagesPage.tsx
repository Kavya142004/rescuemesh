import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { MessageRow } from "../components/MessageRow";
import {
  Button,
  buttonClass,
  Card,
  EmptyState,
  PageHeader,
  QueryState,
  Select,
} from "../components/ui";
import { api, query, type Page } from "../lib/api";
import { useUser } from "../lib/auth";
import { useFilters } from "../lib/hooks";
import { priorities, type Message } from "../lib/mesh";
import { useNetwork } from "../lib/useNetwork";
import { deskRoles } from "../navigation";

export function MessagesPage() {
  const isDesk = deskRoles.includes(useUser().role);
  const { get, setFilter } = useFilters();
  const page = Number(get("page")) || 1;
  const status = get("status") || (isDesk ? "open" : "all");
  const params = query({ status, priority: get("priority"), page });
  const messages = useQuery({
    queryKey: ["messages", params],
    queryFn: () => api.get<Page<Message>>(`/messages${params}`),
    placeholderData: keepPreviousData,
    refetchInterval: 3000,
  });
  const stations = useNetwork().data?.stations;

  return (
    <>
      <PageHeader title={isDesk ? "Messages" : "My messages"}>
        {!isDesk && (
          <Link to="/app/new" className={buttonClass()}>
            Write a message
          </Link>
        )}
        <Select
          hideLabel
          label="Status"
          value={status}
          onChange={(event) => setFilter("status", event.target.value)}
          options={[
            { value: "open", label: "Need help" },
            { value: "helped", label: "Help was sent" },
            { value: "all", label: "All messages" },
          ]}
        />
        <Select
          hideLabel
          label="Urgency"
          value={get("priority")}
          onChange={(event) => setFilter("priority", event.target.value)}
          options={[
            { value: "", label: "Every urgency" },
            ...Object.entries(priorities).map(([value, { label }]) => ({
              value,
              label,
            })),
          ]}
        />
      </PageHeader>
      <Card>
        <QueryState query={messages}>
          {({ items, total, page_size }) =>
            total === 0 ? (
              <EmptyState title="No messages">
                {isDesk
                  ? "Nothing arrived that fits this filter."
                  : "You have not written anything."}
              </EmptyState>
            ) : (
              <div className="-m-5">
                <ul className="divide-y divide-line">
                  {items.map((message) => (
                    <li key={message.id}>
                      <MessageRow
                        message={message}
                        station={
                          stations?.find((s) => s.id === message.from_id)?.name
                        }
                      />
                    </li>
                  ))}
                </ul>
                {total > page_size && (
                  <div className="flex items-center justify-between gap-3 border-t border-line p-4">
                    <span className="text-muted">{total} messages</span>
                    <span className="flex gap-2">
                      <Button
                        variant="secondary"
                        disabled={page === 1}
                        onClick={() => setFilter("page", String(page - 1))}
                      >
                        Back
                      </Button>
                      <Button
                        variant="secondary"
                        disabled={page * page_size >= total}
                        onClick={() => setFilter("page", String(page + 1))}
                      >
                        More
                      </Button>
                    </span>
                  </div>
                )}
              </div>
            )
          }
        </QueryState>
      </Card>
    </>
  );
}
