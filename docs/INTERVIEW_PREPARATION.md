# Resume and interview preparation

Read the code before you use this. If you cannot explain a line below in your own words, look at
the file that is named next to it.

## Resume entry

**RescueMesh: Self-Healing Emergency Communication Network using NLP** | C, UDP sockets, Python, Flask, React, TypeScript, MySQL, TensorFlow/Keras, ONNX, Docker

- Built a self-healing mesh network in C (UDP, link-state routing, Dijkstra, ETX link costs, acknowledgements, store-and-forward) that delivered 100% of 720 messages after a quarter of the stations failed, compared with 83.5% for fixed routes, with a median repair time of 3.6 s.
- Fine-tuned a MiniLM transformer in Keras on 18,421 real disaster messages and combined it with a TF-IDF model to recognize what people need (macro F1 0.64, words only 0.59), with word-level explanations and quantization to 23 MB.
- Developed a Flask, React and MySQL control center with a live network map, two-way messages, failure exercises and role-based access, covered by 71 automated tests.
- Secured the radio protocol with SipHash-2-4 signatures and replay protection in C, checked with official test vectors and AddressSanitizer.

## 60-second explanation

"RescueMesh brings emergency messages to a rescue center when the phone network is gone. A town has small radio stations, and each one
is a real program in C that knows only what it hears. The stations measure their links, tell each other about them and calculate
the best ways with Dijkstra. When I cut the power of a station, the others notice it and use another way, in about
4 seconds. I tested it with 24 random towns: with a quarter of the stations gone, 100% of the messages still arrived, and only
83% without the repair. A transformer reads the messages, marks the important words and puts those with a life in danger first. The radio is calculated from
measurements in a real city, so the next step would be real LoRa hardware."

## Architecture in short

`station.c` is the program of one station and `routes.c` calculates the ways. `radio.py` takes packets from one station and gives
them to the stations nearby. `operator.py` starts the stations and saves in MySQL what arrived.

## 20 questions and answers

1. **What does self-healing mean here?** Nobody tells the stations what to do after a break. Each one notices missing neighbours, tells the others and calculates new ways.
2. **How does a station notice that a neighbour is gone?** In two ways: no hello packet for four seconds, or four attempts to send a message without an answer. The second one is faster when there is traffic.
3. **What is link-state routing?** Every station knows the links of all stations and calculates the ways itself. OSPF in normal networks works like this.
4. **Why not flood every message?** With flooding each message is sent by every station. Radio time is rare, and it gets worse with every new station.
5. **How does Dijkstra work?** Start with cost 0 at the own station. Always take the nearest station that is not finished and check if its neighbours can be reached cheaper through it. I need the first hop of each way, so I save it too.
6. **What is ETX?** The expected number of transmissions: 1 divided by the chance that the packet and its confirmation both arrive. Two good links are often better than one bad link.
7. **How do you stop packets that run in a circle?** Every packet carries the stations it has passed, and each station remembers message numbers. A known message is confirmed but not sent again.
8. **Why UDP and not TCP?** TCP would hide exactly what a radio does: lose packets. The confirmations have to be my own.
9. **How do you test C code that gets packets from outside?** The tests send 3,000 random packets to programs that are compiled with AddressSanitizer. Wrong memory access would stop them, and the test checks that they still run.
10. **Why did you accept that only 41% of the life alarms are right?** The other mistake is worse. A false alarm costs a minute of reading, a missed one can cost a life. I moved the limit in this direction with validation data.
11. **Is the transformer better than a simple model?** Alone hardly: 0.62 and 0.59 average F1. Together they reach 0.64. The labels were made quickly by many people, so nobody can reach 1.0 with them. I show all numbers.
12. **What is fine-tuning?** MiniLM learned language from millions of texts. I started with its weights, added one output layer and trained everything for three epochs with a very small learning rate (0.00005), so it does not forget what it knows.
13. **What does attention do?** Every word looks at all other words and takes over what is important. In “no water” the word “water” gets a different meaning than in “the water is back”.
14. **How do you stop false packets?** A keyed hash (SipHash) over the whole packet and a counter that must grow. Without the key nobody can calculate the signature, and a recorded packet has an old counter.
15. **How do you explain a decision?** I leave out one word after the other and ask the network again. When the answer gets much weaker, the word was important. This needs no extra model (`find_reasons`).
16. **What would change with real LoRa modules?** The two functions that send and receive. And the timing: LoRa is slow and may only send 1% of the time in many countries, so hello packets every second are not possible.
17. **How does login work?** The server checks the Argon2 hash and returns a short access token (JWT) that stays in memory, plus a refresh token in an HttpOnly cookie. JavaScript cannot read that cookie, so an XSS bug cannot steal it (`api/auth.py`).
18. **What is refresh token rotation?** Every use returns a new refresh token, and the old one ends 30 seconds later. The 30 seconds are needed because a page can be reloaded before the new cookie arrives. Without them, a fast double reload signed the user out, which I found while testing.
19. **How do you stop a user from reading data of others?** Every query filters by owner. A foreign ID gives 404, not 403, so nobody learns that it exists. There are tests for this.
20. **Why MySQL and not MongoDB?** The data has clear relations and I need foreign keys, transactions and grouped queries.

## Questions about devices

- **How does the app work on different devices?** One React app with responsive Tailwind classes. Phones get a bar at the bottom, tablets a menu button, laptops a fixed menu. `frontend/e2e/devices.spec.ts` opens every page in five sizes and fails when something is too wide.
- **What makes it installable?** A manifest with name and icons, and a service worker (`frontend/public/sw.js`) that keeps the files of the app. It never saves answers of the API, because they can hold personal data.
- **Why is there a Caddy container?** Browsers give the camera, the sensors and the service worker only to HTTPS or `localhost`. Caddy makes a certificate for the home network and passes the requests to the app.

## Challenges and solutions

| Challenge | Solution |
| --- | --- |
| A hello timer alone notices a lost station only after four seconds | A failed confirmation removes the link at once and spreads the news, instead of waiting for the hello timer |
| A station that loses its power forgets the messages in its queue | Receipt from the center, sending again from the first station, and the app keeps every message until it is delivered |
| A radio link can work in only one direction | Dijkstra uses a link only when both stations report it |
| A random radio would make the tests random too | The tests set each link to 0% or 100%. A separate test loses packets on purpose |
| The transformer alone was hardly better than counting words | I measured both and their mean on validation messages. They make different mistakes, so I use both |
| A new station starts with counter 0 after a power cut, and the others would drop its packets | The counter starts with the time, so it always grows |

## Possible improvements

- Run the station program on ESP32 boards with LoRa.
- Own keys for each station and encryption.
- Triage for Hindi and Marathi with a multilingual model.
- Read the battery from real hardware.
