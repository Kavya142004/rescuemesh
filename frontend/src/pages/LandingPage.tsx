import { Link } from "react-router-dom";
import { Brand } from "../components/Brand";
import { Recording } from "../components/Recording";
import { buttonClass, cx } from "../components/ui";
import { useAuth } from "../lib/auth";

const steps = [
  {
    title: "Listen",
    text: "Every station says hello once a second. The others count how many of these packets arrive, so they know how good each link is.",
  },
  {
    title: "Tell",
    text: "Each station tells the whole town about its links. So everybody can draw the same map and find the best way on it.",
  },
  {
    title: "Repair",
    text: "When a neighbour is silent for four seconds, it is gone. The stations calculate new ways without asking anybody.",
  },
];

export function LandingPage() {
  const { user } = useAuth();
  return (
    <div className="min-h-dvh bg-page">
      <header className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-5 py-5">
        <Brand />
        <Link
          to={user ? "/app" : "/login"}
          className={buttonClass("secondary")}
        >
          {user ? "Open the map" : "Sign in"}
        </Link>
      </header>
      <main className="mx-auto max-w-6xl px-5 pb-16">
        <section className="grid items-end gap-x-12 gap-y-4 pt-6 pb-8 md:grid-cols-[1.5fr_1fr]">
          <h1 className="text-5xl leading-[1.04] font-extrabold tracking-tight sm:text-6xl">
            When the phone network is gone, the message still arrives.
          </h1>
          <div>
            <p className="text-lg">
              RescueMesh connects a town with small radio stations. They pass
              messages on, and when a station is lost, they find another way.
            </p>
            <Link
              to={user ? "/app" : "/register"}
              className={cx(buttonClass(), "mt-5 h-12 px-6 text-base")}
            >
              {user ? "Open the map" : "Create an account"}
            </Link>
          </div>
        </section>
        <Recording />
        <p className="mt-3 text-sm text-muted">
          A recording of 18 real station programs. The radio between them is
          calculated from measurements in a real city.
        </p>

        <section className="mt-20 grid gap-x-14 gap-y-8 lg:grid-cols-[1fr_1.7fr]">
          <h2 className="text-4xl leading-tight font-bold">
            No station is the boss
          </h2>
          <dl className="divide-y divide-line-strong border-y border-line-strong">
            {steps.map(({ title, text }) => (
              <div
                key={title}
                className="grid gap-1 py-5 sm:grid-cols-[8rem_1fr]"
              >
                <dt className="text-lg font-bold">{title}</dt>
                <dd className="max-w-prose">{text}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section className="mt-20 grid gap-x-14 gap-y-10 md:grid-cols-2">
          <div>
            <h2 className="text-3xl font-bold">A life in danger goes first</h2>
            <p className="mt-3 text-lg">
              A neural network reads each message and suggests what is needed:
              rescue, a doctor, water, food or a place to sleep. Everybody can
              say that it is more urgent than that.
            </p>
          </div>
          <div>
            <h2 className="text-3xl font-bold">You see that it arrived</h2>
            <p className="mt-3 text-lg">
              The rescue center sends a receipt back. If a station has no power,
              the message waits and is sent again when there is a way.
            </p>
          </div>
        </section>
        <footer className="mt-20 border-t border-line-strong pt-8 text-sm text-muted">
          <p className="max-w-prose">
            A student project, not an emergency service. In an emergency call
            the emergency number of your country. Radio measurements: LoRa RSSI
            data by Emanuele Goldoni and others (CC BY-SA 4.0). The language
            model is based on MiniLM (Apache License 2.0).
          </p>
        </footer>
      </main>
    </div>
  );
}
