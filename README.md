# RescueMesh: Self-Healing Emergency Communication Network using NLP

After an earthquake or a flood the phone network is often gone. RescueMesh connects a town with small radio stations that
pass messages on to a rescue center. When stations are lost, the others notice it and find new ways without any central computer.
Every station is an own program written in C. The radio between them is calculated from measurements in a real city.

![The network after a break](docs/screenshots/network.png)

| Start page | Messages, most urgent first | The way of one message |
| --- | --- | --- |
| ![Start page](docs/screenshots/start.png) | ![Messages, most urgent first](docs/screenshots/messages.png) | ![The way of one message](docs/screenshots/message.png) |

## Features

- **Self-healing network:** every station finds its neighbours, measures the links and calculates the best ways with Dijkstra.
- **Nothing gets lost silently:** each hop is confirmed, the center sends a receipt, and messages wait in a queue when there is no way.
- **Life in danger first:** a neural network reads each message, suggests what is needed and how urgent it is. People can make it more urgent.
- **Signed radio packets:** every packet has a counter and a signature (SipHash). False and repeated packets are dropped.
- **Batteries:** stations with a weak battery tell it to the others, and the ways go around them while it is possible.
- **NLP that explains itself:** the app marks the words that led to the decision, so a coordinator can check it in a second.
- **How many people?** The number of people is read out of the text, for example "12 families".
- **Live map:** links, the way of each station and flying messages. Click on a station and cut its power.
- **Exercise:** break three random stations and see how many seconds the repair takes.
- **Answers:** the rescue center writes back over the same network.
- **No internet needed for the map:** it is drawn by the app.
- **Phone, tablet, laptop:** installable app, QR code in the settings, and a page opens again without a connection.
- Roles for citizens, coordinators and administrators, audit log, notifications, dark theme.

## Machine learning results

**1. Does the self-healing help?** `bench/benchmark.py` starts the real station programs in 24 random towns with 16 stations.
Then 4 stations lose their power and 30 messages are written in ten seconds. Each town runs twice.

| | Messages that arrived | All ways work again (median) |
| --- | --- | --- |
| **With self-healing** | **100%** of 720 | **3.6 s**, slowest 4.0 s |
| Ways never change | 83.5% | never |

The lost stations were chosen so that the rest is still connected. Without a radio way nobody can deliver a message.

**2. Which help does a message ask for?** Two models answer together, and their mean decides:

- The transformer MiniLM (22,729,771 weights) understands meaning. I built its layers in Keras, loaded the public weights and trained all layers further.
- A model with 33,673 words and pairs of words (TF-IDF and logistic regression) remembers exact words.

Both learned from 18,421 real messages, for example from the earthquake in Haiti in 2010, and were tested with 5,243 others.

| Need | Test messages | Found | Alarms that are right |
| --- | --- | --- | --- |
| **Life in danger** (rescue or medical) | 741 | 76% | 41% |
| Medical help | 618 | 66% | 61% |
| Rescue | 193 | 26% | 58% |
| Water | 326 | 71% | 76% |
| Food | 601 | 80% | 83% |
| Shelter | 475 | 76% | 70% |
| Roads and power | 526 | 57% | 54% |

| Average F1 of the six needs | |
| --- | --- |
| **Both together** | **0.64** |
| Only the transformer | 0.62 |
| Only counting words | 0.59 |

For "life in danger", 41% of the alarms are right with both, and 33% when the app only counts words.
The transformer alone was a disappointment: with these labels it is hardly better than counting. In version 1 a smaller network (GloVe and Conv1D) had
the same average F1 with another split of the messages, where counting words reached 0.62. So the improvement is real, but small.

**Limits:** the app misses 24% of the messages about life and death. That is why everybody can mark a message as
urgent, and the network can never make it less urgent than the person said.

**3. How far does the radio reach?** `ml/fit_radio.py` fits the usual path loss formula to LoRa measurements at 11 places in a city:
signal = -2.4 - 10 x 4.34 x log10(distance), plus 9.03 dB for different walls. At 603 metres every second packet is lost.

## Technology

| Part | Used |
| --- | --- |
| Frontend | React 19, TypeScript, Tailwind CSS, TanStack Query, Vite |
| Backend | Python 3.13, Flask, SQLAlchemy 2, Alembic, Pydantic |
| Database | MySQL 8.4 |
| Machine learning | TensorFlow and Keras (training), ONNX Runtime (prediction), scikit-learn, NumPy, Pandas |
| Stations | C11, UDP sockets, link-state routing with Dijkstra, SipHash-2-4 signatures, tested with AddressSanitizer and UndefinedBehaviorSanitizer |
| Testing | Pytest with a real MySQL, Vitest, Playwright |
| Delivery | Docker, Docker Compose, GitHub Actions |

## Architecture

```mermaid
flowchart LR
  B[React: live map, messages] -->|every second| A[Flask routes]
  A --> D[(MySQL)]
  A --> X[Triage network, ONNX]
  A --> O[operator.py]
  O -->|start and stop| S1[Station 1, C program]
  O --> S2[Station 2, C program]
  O --> S3[Station ..., C program]
  S1 <-->|UDP| R[radio.py: loses packets by distance]
  S2 <-->|UDP| R
  S3 <-->|UDP| R
  R -->|arrived, receipt| O
```

Each station is an own process and knows only what it hears over the radio. `radio.py` takes the place of the air: it gets every
packet and gives it to the stations nearby, with a chance that depends on the distance. The web app cannot tell the stations
their ways, it can only watch.

## Database

```mermaid
erDiagram
  USERS ||--o{ MESSAGES : writes
  STATIONS ||--o{ MESSAGES : "from and to"
  MESSAGES |o--o{ MESSAGES : answers
  NETWORK_EVENTS
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ REFRESH_TOKENS : has
  USERS ||--o{ AUDIT_LOGS : causes
```

## Run it

### With Docker (easiest)

```bash
cp .env.example .env
```

Fill in `JWT_SECRET`, `MYSQL_PASSWORD` and `DEMO_PASSWORD` in `.env`, then:

```bash
docker compose up --build -d
```

```bash
docker compose exec app python -m app.cli seed
```

Open http://localhost:8000. Demo accounts: `citizen@example.com` and `coordinator@example.com` and `admin@example.com`.

### On a phone, tablet or another computer

1. Connect both devices to the same Wi-Fi and open **Settings** in the app.
2. Type the IP address of the computer (Windows: `ipconfig`, Linux: `hostname -I`) and scan the QR code with the phone.
3. The phone opens `https://<IP address>:8411`. The first time it warns about the certificate, because the
   computer made it itself: choose "Advanced" and continue.

The layout changes with the screen: a bar at the bottom on phones, a menu button on tablets, a fixed menu on laptops.
"Add to Home Screen" puts the app on the phone. A real installation with an offline copy needs a trusted certificate,
so it works on `localhost` and after a deployment. A browser test opens every page in five sizes, from 360 to 1920 pixels.
If the phone finds no page, allow port 8411 in the firewall of the computer.

### Without Docker

You need Python 3.13, Node 22 and MySQL 8. Create a database called `rescuemesh` and set
`DATABASE_URL` and `JWT_SECRET` in `.env`.

```bash
cd backend && python -m venv .venv && source .venv/bin/activate && pip install -r requirements-dev.txt
```

```bash
alembic upgrade head && python -m app.cli seed && flask --app app.main run --port 8000 --debug
```

In a second terminal:

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5173.

### Environment variables

| Name | Needed | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | yes | MySQL address |
| `JWT_SECRET` | yes | At least 32 random characters |
| `ENVIRONMENT` | no | `production` turns on secure cookies (needs HTTPS) |
| `DEMO_PASSWORD` | no | Password for the demo accounts |

## Tests

```bash
cd backend && pytest
```

```bash
cd frontend && npm test
```

```bash
cd frontend && BASE_URL=http://localhost:8000 DEMO_PASSWORD=your-demo-password npm run e2e
```

`pytest` needs a MySQL server at `root:mysql@127.0.0.1:3306` (or set
`TEST_DATABASE_URL`). See [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md) for the last results.

## API

Main routes (all start with `/api/v1`):

| Method and path | What |
| --- | --- |
| `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` | Sessions |
| `GET /network` | Stations, links, flying messages and events |
| `POST /stations/{number}/switch` | Cut the power or switch it on (rescue center) |
| `POST /network/break`, `POST /network/repair` | Exercise: break random stations, repair all (rescue center) |
| `POST /messages/read` | What does the network understand? |
| `POST /messages` | Give a message to a station |
| `GET /messages?status=&priority=` | Own messages, or everything that arrived in the center |
| `GET /messages/{id}` | One message with its way and answers |
| `POST /messages/{id}/answers`, `POST /messages/{id}/helped` | Answer, or note that help was sent (rescue center) |
| `GET /model-card` | Results of benchmark, triage and radio |
| `/admin/users`, `/admin/audit` | Administration |

## Train the model again

The trained model, the radio numbers and the benchmark are in `backend/app`. To make them again, install `tensorflow`, `tf2onnx`,
`scikit-learn` and `pandas`, and run in `backend/`:

```bash
python -m ml.train_triage <folder with the message files> <model.onnx of MiniLM>
```

```bash
python -m bench.benchmark
```

The first lines of `ml/train_triage.py` and `ml/fit_radio.py` say where the data comes from. `python -m bench.record_demo` records the animation
of the start page.

**Your own town:** write a CSV file with `number,name,x,y,center` (metres, one center with `yes`), load it with
`python -m app.cli stations stations.csv` and restart the app.

## Deploy and publish

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) and [docs/GITHUB.md](docs/GITHUB.md). More about the
decisions is in [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md).

## License

MIT for the code. The radio numbers in `radio.json` come from the LoRa RSSI data of Goldoni, Prando, Vizziello, Savazzi and Gamba (CC BY-SA 4.0) and
keep this license. MiniLM (all-MiniLM-L6-v2, sentence-transformers): Apache License 2.0. The training messages ("Multilingual Disaster Response
Messages", Figure Eight / Appen) are public, but I could not confirm their license. They are not in this repository, only the
trained weights are.
