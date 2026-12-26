import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { expect, test, vi } from "vitest";
import { TownMap } from "../components/TownMap";
import {
  describe as describeMessage,
  size,
  took,
  type Message,
} from "../lib/mesh";
import { NewMessagePage } from "../pages/NewMessagePage";

const station = { is_on: true, waiting: 0, way: [2, 1] };
const network = {
  stations: [
    {
      ...station,
      id: 1,
      name: "Rescue center",
      x: 100,
      y: 100,
      is_center: true,
      way: [1],
    },
    { ...station, id: 2, name: "Library", x: 400, y: 100, is_center: false },
    {
      ...station,
      id: 3,
      name: "Mill",
      x: 700,
      y: 100,
      is_center: false,
      is_on: false,
      way: null,
    },
  ],
  links: [{ a: 1, b: 2, cost: 10 }],
  hops: [],
  events: [],
};
const message = { delivered_at: null, helped_at: null } as Message;

test("counts bytes, not letters", () => {
  expect(size(" help ")).toBe(4);
  expect(size("मदद")).toBe(9);
});

test("shows short and long times", () => {
  const at = (seconds: number) =>
    new Date(Date.UTC(2026, 0, 1) + seconds * 1000).toISOString();
  expect(took(at(0), at(1.5))).toBe("1.5 seconds");
  expect(took(at(0), at(300))).toBe("5 min");
  expect(took(at(0), at(3 * 3600))).toBe("3 h");
});

test("describes what happened to a message", () => {
  expect(describeMessage(message).text).toBe("Waits for a way");
  expect(describeMessage({ ...message, delivered_at: "2026-01-01" }).text).toBe(
    "Arrived",
  );
  expect(describeMessage({ ...message, helped_at: "2026-01-01" }).text).toBe(
    "Help was sent",
  );
});

test("a station can be chosen with the mouse and the keyboard", () => {
  const choose = vi.fn();
  render(
    <TownMap
      stations={network.stations}
      links={network.links}
      onSelect={choose}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "Library, on" }));
  fireEvent.keyDown(screen.getByRole("button", { name: "Mill, off" }), {
    key: "Enter",
  });
  expect(choose.mock.calls).toEqual([[2], [3]]);
});

test("writes a message from the chosen station", async () => {
  const requests: { path: string; body: unknown }[] = [];
  vi.stubGlobal("fetch", async (path: string, options: RequestInit) => {
    if (options.body)
      requests.push({ path, body: JSON.parse(String(options.body)) });
    const answer = path.endsWith("/network")
      ? network
      : {
          id: 5,
          needs: ["water"],
          priority: 2,
          people: "3 workers",
          reasons: ["water"],
        };
    return new Response(JSON.stringify(answer), { status: 200 });
  });
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <NewMessagePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  fireEvent.click(await screen.findByRole("button", { name: "Mill, off" }));
  expect(screen.getByText(/Mill has no power/)).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("What do you need?"), {
    target: { value: "We need water" },
  });
  expect(
    await screen.findByText(/Understood: water, 3 workers/),
  ).toBeInTheDocument();
  expect(screen.getByText("water", { selector: "mark" })).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await waitFor(() =>
    expect(requests.at(-1)).toEqual({
      path: "/api/v1/messages",
      body: { station_id: 3, text: "We need water", in_danger: false },
    }),
  );
});
