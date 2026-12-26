# Project plan

**Problem.** When towers have no power, people cannot call for help and rescue teams do not know where to go. Normal networks have a center. When it is gone, everything is gone.

**Solution.** Cheap radio stations form a network without a center. Each station passes messages on and repairs its ways alone. A triage network sorts the messages, so the most urgent ones are read first.

**Users.** Citizens who need help, coordinators in the rescue center who answer and send teams, and an administrator who manages accounts.

## Functional requirements

1. Bring a message to the center over several stations.
2. Find a new way when stations are lost, without a central computer.
3. Confirm to the sender that the message arrived.
4. Send urgent messages first.
5. Show the network and its repairs live.

## Non-functional requirements

- A station must not crash because of a broken packet.
- No message is lost silently.
- A false or repeated packet must not change the network.
- The network is measured with real programs and not with a formula.
- The map works without internet.
- Security: Argon2 password hashes, short access tokens, rotating refresh cookies, rate limits, audit log. Data of other users answers 404.

## Real processes instead of a simulation

It would be easier to calculate the network in one Python loop. But then every "station" could see everything. With own C programs that
only get UDP packets, the network really has to find out what happened. "Cut the power" kills the process with SIGKILL.

## Link-state routing

Every station tells the whole network about its neighbours (flooding with a sequence number), and everybody calculates the shortest
ways with Dijkstra. Compared with distance vectors there is no "counting to infinity" after a break. The price are more packets,
which is fine for up to 31 stations.

## What is a good link?

Not the shortest number of hops. A link that loses half of the packets needs two attempts. The cost of a link is the expected number
of transmissions (ETX), measured with the hello packets of the last seconds.

A station with less than half of its battery makes its links more expensive (factor 1.5, below 20% factor 2.2). Messages then go around it, but
it is still used when there is no other way.

## Signed packets

Anybody with a radio could send false tables and break the network. Every packet ends with a counter and 8 bytes of SipHash-2-4, calculated with a secret key
that all stations share. A wrong signature or an old counter means that the packet is dropped. SipHash is made for short messages and has only additions,
rotations and XOR, so it also fits on a small microcontroller. The code is tested with the official test vectors. The packets are signed, but not
encrypted: others can still read them.

## Two kinds of confirmation

Each station confirms each hop. After four attempts without an answer the link is removed at once, before the hello timer
notices it. The center also sends a receipt to the first station. If it does not come, the message is sent again. A list of known message
numbers stops copies.

## When there is no way

The message stays in the queue of the station, sorted by urgency. A station without power forgets its queue, so the app gives
all messages without delivery to the stations again every five seconds.

## Which words were the reason?

The network is asked once with the whole message and once for every word that is left out. All versions go through the network together,
so this takes only a few milliseconds.

## Why did the network decide this?

The app leaves out one word after the other and asks both models again. The words whose absence changes the answer most are marked.
This works with every kind of text model.

## Why two models?

They make different mistakes. The transformer knows that "wounded" and "injured" are similar, the other one remembers rare words. The mean of two
different models is better than each of them, and the second one costs only 1 MB and less than a millisecond.
The transformer is saved with 8 instead of 32 bits for each weight: 23 MB instead of 90 MB, and the average F1 stayed the same (0.62).

## The limit for "life in danger"

A missed message is worse than a false alarm. The limit was chosen with validation messages so that 75% are found.
The network can suggest, but a person can always say "a life is in danger".

## Folder structure

```
backend/
  app/api/        Flask routes (network.py and messages.py are the main ones)
  app/network/    radio.py (the air), mesh.py (starts the stations, reads their tables)
  app/services/   operator.py connects the database with the running network
  app/ml/         triage.py (which help, how urgent), pieces.py and words.py (the two models)
  bench/          benchmark and the recording for the start page
  ml/             training and the radio measurements
  ../mesh/        station.c, routes.c (Dijkstra), seal.c (signatures) and packets.h (format of the packets)
  app/api/        routes: check input and owner, call services
  app/db/         tables and database session
  app/core/       settings, security, errors, cache, logging
  alembic/        database migrations
  tests/
frontend/src/     pages, components, lib, test
frontend/e2e/     browser test
```
