# Development progress

| Phase | Status |
| --- | --- |
| 1 Planning and architecture | Done |
| 2 Frontend | Done |
| 3 Backend | Done |
| 4 Database | Done |
| 5 Machine learning | Done |
| 6 Security and performance | Done |
| 7 Testing | Done |
| 8 Docker | Done. Online deployment: **not done**, needs your hosting account |
| 9 Documentation | Done. Publishing: `docs/GITHUB.md` |
| 10 Resume and interview | Done |

## Last test run

| Tests | Result |
| --- | --- |
| Backend (Pytest, MySQL 8.4) | 50 passed |
| Frontend (Vitest) | 16 passed |
| Browser (Playwright, against the Docker container) | 5 passed |
| Docker image | builds, container is healthy, migrations and seed work |

## Version 2: weak points and what was done

| Weak point | Change | Result |
| --- | --- | --- |
| Words with the same meaning were not understood (“my roof is gone” against “house collapsed”) | MiniLM transformer, fine-tuned in Keras, together with the word model | macro F1 0.64 (words only 0.59 on the same test) |
| Anybody with a radio could send false messages or routes | SipHash-2-4 signature and replay protection in C | official test vectors, attack tests against real stations |
| Batteries were not considered | Every station tells its battery, routes avoid weak ones | tested with real station programs |
| The benchmark had to be repeated because the station program changed | 24 new runs in random towns | 100% of the messages arrive (fixed routes 83.5%), repaired after 3.6 s |
| Only a website for a laptop | Layouts for phone, tablet and large screens, installable app, HTTPS in the home network with QR code | every page tested in five sizes |

## Known limits

- No password reset by email (needs a mail provider).
- The radio is calculated, not real hardware. For real LoRa modules only the functions that send and receive packets have to be changed.
- The time is faster than in reality. LoRa needs up to a second for one packet, and in many countries a station may send only 1% of the time. The hello packets would have to be rarer, so a repair would need minutes.
- Packets are signed, but not encrypted. Somebody with a radio could read messages. All stations share one key, so a stolen station means a new key for all.
- The battery is calculated from the packets that a station sends, not measured.
- At most 31 stations, because every station tells everybody about its links.
- The triage reads only English. Messages in other languages arrive, but a person has to mark them as urgent.
- The town and its stations are invented.
- The GitHub Actions workflow had not run on GitHub yet when this was written. The linter, the tests and the Docker build were run by hand.

## Next step

Publish to GitHub and deploy (see `docs/GITHUB.md` and `docs/DEPLOYMENT.md`).
