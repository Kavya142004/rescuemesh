import type { Tone } from "../components/ui";

export type Place = {
  id: number;
  name: string;
  x: number;
  y: number;
  is_center: boolean;
};
export type Station = Place & {
  is_on: boolean;
  battery: number; // in %
  waiting: number; // messages in its queue
  way: number[] | null; // to the rescue center, null: cut off
};
export type Link = { a: number; b: number; cost: number };
export type Hop = {
  id: string;
  message: number;
  a: number;
  b: number;
  receipt: boolean;
  age: number;
};
export type NetworkEvent = {
  id: number;
  kind: "on" | "off" | "healed" | "battery";
  text: string;
  seconds: number | null;
  created_at: string;
};
export type Network = {
  stations: Station[];
  links: Link[];
  hops: Hop[];
  events: NetworkEvent[];
};

export type Need =
  "rescue" | "medical" | "water" | "food" | "shelter" | "infrastructure";
export type Reading = {
  needs: Need[];
  people: string | null; // "40 people"
  priority: number;
};
export type Message = Reading & {
  id: number;
  sender: { full_name: string };
  from_id: number;
  to_id: number;
  text: string;
  created_at: string;
  delivered_at: string | null;
  confirmed_at: string | null;
  way: number[];
  helped_at: string | null;
};
export type MessageDetail = Message & { answers: Message[]; reasons: string[] };

export const needs: Record<Need, string> = {
  rescue: "Rescue",
  medical: "Medical help",
  water: "Water",
  food: "Food",
  shelter: "Shelter",
  infrastructure: "Roads and power",
};
/** What the network understood, for example "medical help, 2 children" */
export const summarize = ({ needs: found, people }: Reading) =>
  [...found.map((need) => needs[need].toLowerCase()), people]
    .filter(Boolean)
    .join(", ");

export const priorities: Record<number, { label: string; tone: Tone }> = {
  1: { label: "Life in danger", tone: "danger" },
  2: { label: "Basic needs", tone: "warning" },
  3: { label: "Information", tone: "neutral" },
};

export const percent = (value: number, digits = 0) =>
  `${(value * 100).toFixed(digits)}%`;

/** Bytes, because a radio packet has room for 200 of them and Hindi letters need three each. */
export const size = (text: string) =>
  new TextEncoder().encode(text.trim()).length;

/** "1.2 seconds", "3 min" or "2 h" between two times */
export function took(from: string, to: string) {
  const seconds = Math.max(
    (new Date(to).getTime() - new Date(from).getTime()) / 1000,
    0.1,
  );
  if (seconds < 60) return `${seconds.toFixed(1)} seconds`;
  return seconds < 5400
    ? `${Math.round(seconds / 60)} min`
    : `${Math.round(seconds / 3600)} h`;
}

/** What happened to a message, in one line. */
export function describe(message: Message): { text: string; tone: Tone } {
  if (message.helped_at) return { text: "Help was sent", tone: "success" };
  if (message.delivered_at) return { text: "Arrived", tone: "accent" };
  return { text: "Waits for a way", tone: "warning" };
}
