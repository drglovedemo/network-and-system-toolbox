# Health Multitool: tool flows in detail

Step by step, with every threshold, for the longer tools. ARCHITECTURE.md section 5 has the one-line summaries and
the other flows; if the two disagree, the code and ARCHITECTURE.md win.

- **Speed test:** Start → a job (`ctx.jobs`) → `logic.run_test`: `platform.program_path('librespeed-cli')` (None → the
  page shows "Limited" + Install) → `platform.stream_program([...,'--json-stream','--concurrent','6'(,'--server',id)])`.
  The program prints one JSON object per line: a `phase` line (ping / download / upload), a `progress` line every second
  (percent of the 15 s stage, Mbps so far) and a final `result` line; progress bar: ping 0-8 %, download 8-54 %, upload
  54-100 %. Anything else it prints (for people) goes to stderr and is only kept to explain a failure. The result becomes
  a `SpeedRow` (the report's client address and provider are dropped), is saved in `core.history` and old history is pruned
  (`history_days`), then the page shows it and reloads the chart (the history is read in a job). Cancel stops the program
  and its children at once; nothing is saved. A history that cannot be written does not hide the result: the page says so.
  Verdict (`logic.ACTIVITIES`, named constants): browsing and email ≥ 1 / 0.5 Mbps down/up, ping ≤ 300 ms, jitter ≤ 100;
  HD video ≥ 5 Mbps down; video calls ≥ 3 / 3 Mbps, ping ≤ 150, jitter ≤ 40; online games ≥ 5 / 1 Mbps, ping ≤ 60, jitter
  ≤ 30; 4K video ≥ 25 Mbps down. Fails browsing → critical; fails HD video or video calls → warning; only games / 4K
  missing → good (still named). From 400 Mbps the page adds a note that the program can read about 10 % below a browser
  test (PROJECT-PLAN risk 2: measured). The server list (`librespeed-cli --list`, lines `12: Name (url) [Sponsor…]`) is
  only loaded on a click in Settings; the pick is saved as `speedtest_server`.
- **Install a helper program:** Install button (setup window / Settings / Speed test page) → job `core.install.install`:
  download the pinned https file (`core.programs.Download`: address, SHA-256, size) to `programs/<name>.download` → check
  the SHA-256 (a mismatch is thrown away with a plain message) → copy only the program out of the archive (zip on Windows,
  tar.gz on Mac; never a path from inside the archive, never extractall) → `programs/<name>.exe.new` → replace. Cancel or a
  failure removes the partial files. librespeed-cli 1.0.15: Windows `windows_amd64.zip` (4.1 MB), Mac `darwin_arm64.tar.gz`
  (3.8 MB); the checksums are those of the release's own `checksums.txt` and of GitHub's asset digests (both checked).
- **Slow-internet wizard (M4):** the button → one job (`ctx.jobs`) → `wizard.logic.run`; each check is sent to the page
  as it starts and ends (a Qt signal relays it from the job's thread), `job.report` moves one progress bar (connection
  0-2 %, router 2-10, internet 10-18, DNS 18-24, speed 24-100). In order, stopping at the first clear cause:
  1. **Connection:** `platform.connection_type()` + `default_gateway()` (the computer's own router, even when another
     one is typed). No kind of connection and no route out (`NO_GATEWAY`) = "not connected", a critical verdict. On
     Wi-Fi also `platform.wifi_link()`: signal < 40 % (about -80 dBm) warning, < 20 % (about -90 dBm) critical; hidden
     details (Location permission) or no reading = Limited with the reason. A weak signal never stops the wizard: it is
     added to a later home-network or speed cause, or becomes the verdict if nothing else is found.
  2. **Router:** 60 pings 0.1 s apart (the Latency monitor's 60-ping window, faster), stopping after 5 unanswered from
     the start or once 6 are lost (already critical). Same thresholds (`core.checks.ping`). Answers but lossy / slow →
     "your home network" (internet not pinged). Never answers → decided with step 3.
  3. **Internet:** the same to the public server. Router silent + internet fine = the router ignores pings: Limited
     ("check the address you typed in Settings" when one is typed). Both silent → home network (critical). Router fine,
     internet silent / lossy / slow → "beyond your router: your internet provider". Router unknown (no address, VPN) →
     the internet alone, worded as unsure. No pings allowed at all → both Limited, the wizard goes on.
  4. **DNS:** `core.checks.dns` asks `one.one.one.one` (the same addresses everywhere) 3 times of your DNS (up to 3) and
     Cloudflare, Google, Quad9. Your DNS silent, much slower than a public one, giving other answers, or nobody
     answering → a cause with what to do. Slow everywhere → a hint only.
  5. **Speed:** `core.checks.speed.run_test` (saved in the history like any test; not installed → Limited, not a
     cause), then compared with earlier tests over the same kind of connection in the last 90 days (at least 3; usual =
     median): download or upload ≥ 30 % below usual → warning, "about 40 % below your usual" (rounded to 5); plus
     `assess()` (what the speed is good for). Warning / critical → the cause.
  The verdict: the cause (what is wrong, why) + "What to do" (the wizard only suggests; it changes nothing), the rows
  after it "Not checked". No cause: the worst hint, else "No problem found" (worded without the router when it could not
  be checked). Cancel stops the pings within about a second, DNS at once and the speed test's program at once (stopped
  on a thread of its own so the window never waits). The wizard's own result is not saved (only its speed test).

- **Traceroute (M6):** Trace → a job → `logic.run`: the typed text → `clean_name` → an IPv4 address (typed addresses are
  used as they are; a name is asked of the computer's own DNS, then Cloudflare, Google, Quad9 through `core.checks.dns`).
  `trace` asks `platform.probe(address, ttl, 1 s)` three times at the same time for hop 1, 2, 3 …: Mac = an unprivileged
  ICMP datagram socket with `IP_TTL` (the router where the hop limit runs out sends "time exceeded" quoting our packet;
  matched by its sequence number and destination); Windows = `IcmpSendEcho` with a TTL option (status 11013 + the
  router's address). A hop with no answer is normal. It ends when the site answers, a router says "destination
  unreachable", 8 hops in a row stay silent ("goes quiet") or 30 hops are reached. No text of any program is read, so
  Windows' language does not matter. Verdict, in order: nothing answered (not connected when the computer knows no route
  out, else Limited); a router says no way on (warning; "your own router" or "beyond your router"); your router ≥ 30 ms
  warning, ≥ 100 critical (`core.checks.ping` thresholds) = "your home network"; the end ≥ 100 ms warning, ≥ 250
  critical = slow, naming the hop where the delay jumps (the biggest rise ≥ 30 ms that the later hops never fall back
  below, so a router that is only slow to answer about itself is not blamed) and "beyond your router"; fast but never
  reached = Limited, "goes quiet" (many servers ignore these packets). Reverse names are not looked up. Nothing is saved.
