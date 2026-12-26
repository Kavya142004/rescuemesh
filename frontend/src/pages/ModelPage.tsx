import { useQuery } from "@tanstack/react-query";
import { LineChart } from "../components/charts";
import { Card, PageHeader, QueryState } from "../components/ui";
import { api } from "../lib/api";
import { formatNumber } from "../lib/format";
import { needs, percent, type Need } from "../lib/mesh";

type Run = {
  delivered: number;
  median_seconds: number;
  slowest_5_percent: number;
  median_repair: number | null;
  slowest_repair: number | null;
  networks_repaired: number;
};
type NeedResult = { messages: number; found: number; right: number };
type ModelCard = {
  benchmark: {
    towns: number;
    stations: number;
    lost: number;
    messages: number;
    healing: Run;
    fixed: Run;
  };
  triage: {
    training: number;
    weights: number;
    test: {
      messages: number;
      macro_f1: number;
      needs: Record<Need | "life", NeedResult>;
    };
    transformer: { macro_f1: number };
    simple: { macro_f1: number };
  };
  radio: {
    receivers: number;
    half_distance: number;
    curve: { distance: number; chance: number }[];
  };
};

function Result({ value, text }: { value: string; text: string }) {
  return (
    <div className="flex items-baseline gap-4 border-t border-line py-3">
      <b className="w-24 shrink-0 text-3xl tabular-nums">{value}</b>
      <span>{text}</span>
    </div>
  );
}

function Triage({ triage }: Pick<ModelCard, "triage">) {
  const { test, simple } = triage;
  const rows = Object.entries({ life: "Life in danger", ...needs }) as [
    Need | "life",
    string,
  ][];
  return (
    <Card title="Does it understand the messages?">
      <p className="max-w-prose">
        Tested with {formatNumber(test.messages)} real messages from disasters
        that were not in the training. Most of all it has to notice when a life
        is in danger, so we accept more false alarms there. It still misses{" "}
        {percent(1 - test.needs.life.found)} of them, and that is why people can
        mark a message as urgent themselves.
      </p>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-96 text-left">
          <thead>
            <tr className="border-b border-line-strong text-sm">
              <th className="py-2 pr-4 font-semibold">What is needed</th>
              <th className="py-2 pr-4 text-right font-semibold">Messages</th>
              <th className="py-2 pr-4 text-right font-semibold">Found</th>
              <th className="py-2 text-right font-semibold">
                Alarms that are right
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([need, label]) => (
              <tr key={need} className="border-b border-line tabular-nums">
                <th scope="row" className="py-2 pr-4 font-normal">
                  {label}
                </th>
                <td className="py-2 pr-4 text-right">
                  {formatNumber(test.needs[need].messages)}
                </td>
                <td className="py-2 pr-4 text-right">
                  {percent(test.needs[need].found)}
                </td>
                <td className="py-2 text-right">
                  {percent(test.needs[need].right)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-4 text-sm text-muted">
        Average F1 value of the six needs: {test.macro_f1.toFixed(2)}. Two
        models answer together: a transformer (MiniLM,{" "}
        {formatNumber(triage.weights)} weights) that understands meaning, alone{" "}
        {triage.transformer.macro_f1.toFixed(2)}, and a model that counts words,
        alone {simple.macro_f1.toFixed(2)}. Both learned from{" "}
        {formatNumber(triage.training)} messages.
      </p>
    </Card>
  );
}

export function ModelPage() {
  const card = useQuery({
    queryKey: ["model-card"],
    queryFn: () => api.get<ModelCard>("/model-card"),
  });
  return (
    <>
      <PageHeader title="How good is it?" subtitle="Measured, not guessed." />
      <QueryState query={card}>
        {({ benchmark: b, triage, radio }) => (
          <div className="space-y-5">
            <Card title="Does the repair help?">
              <p className="max-w-prose">
                We built {b.towns} random towns with {b.stations} stations. In
                each town {b.lost} stations lost their power, then{" "}
                {b.messages / b.towns} messages were written in ten seconds.
                Every town ran twice: once with repair and once with ways that
                never change.
              </p>
              <div className="mt-4 grid gap-x-10 md:grid-cols-2">
                <div>
                  <h3 className="mb-2 font-bold">With repair</h3>
                  <Result
                    value={percent(
                      b.healing.delivered,
                      b.healing.delivered === 1 ? 0 : 1,
                    )}
                    text={`of ${formatNumber(b.messages)} messages arrived`}
                  />
                  <Result
                    value={`${b.healing.median_repair} s`}
                    text="until all ways worked again (median)"
                  />
                  <Result
                    value={`${b.healing.slowest_5_percent} s`}
                    text="or less for 95% of the messages"
                  />
                </div>
                <div>
                  <h3 className="mb-2 font-bold">Without repair</h3>
                  <Result
                    value={percent(b.fixed.delivered, 1)}
                    text={`of ${formatNumber(b.messages)} messages arrived`}
                  />
                </div>
              </div>
            </Card>
            <Triage triage={triage} />
            <Card title="How far does the radio reach?">
              <p className="mb-4 max-w-prose">
                The chance that one packet arrives. The curve comes from
                measurements at {radio.receivers} places in a real city. At{" "}
                {radio.half_distance} metres every second packet is lost.
              </p>
              <LineChart
                labels={radio.curve.map((point) => `${point.distance} m`)}
                series={[
                  {
                    name: "Packets that arrive",
                    color: "var(--accent)",
                    values: radio.curve.map((point) => point.chance),
                  },
                ]}
                max={1}
                format={(value) => percent(value)}
                summary="The chance falls from almost 100% at 400 metres to almost 0% at 800 metres."
              />
            </Card>
          </div>
        )}
      </QueryState>
    </>
  );
}
