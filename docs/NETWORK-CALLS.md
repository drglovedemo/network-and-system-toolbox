# Health Multitool: every outbound connection

Moved out of ARCHITECTURE.md section 4, rule 8 ("outbound connections only when the owner acts"). Every connection the app can make, and what triggers it. Add a line here whenever a tool gains a new one. If this page and the code disagree, the code and ARCHITECTURE.md win.

**Outbound connections only when the owner acts** (nothing at start, no telemetry), except the opt-in tray watch below:

- Latency: pings to your router and one public server (1.1.1.1 by default), only while its page is open.
- Wizard (its button): 60 pings each to the same two targets, `one.one.one.one` asked of your DNS and three public
  ones, one speed test.
- DNS: the queries the owner triggers. Traceroute (Trace): three small pings per hop, up to 30 hops, to the site
  typed (its name looked up like the DNS tool does).
- Speed test (Start): a LibreSpeed server; the server list from librespeed.org only on "Get the server list";
  librespeed-cli is never given `--share`, so nothing is uploaded.
- Public IP (Check): one HTTPS request to `https://1.1.1.1/cdn-cgi/trace` (Cloudflare, chosen by the owner on 12
  December 2026); it sees the public address, the time and the program name "Health-Multitool"; nothing is saved.
- Wi-Fi (Scan): the adapter listens for nearby radios; the link is read every 5 s while the page is open, nothing
  sent. Home devices (Scan): one empty UDP message to port 9 to each address of the home network (private ranges
  only, at most a /24, two rounds), then the computer's own neighbour table and reverse names from its own DNS
  server (which may be a public one).
- Helper-program downloads from each publisher (pinned versions, checksums, only after Install); GitHub Releases
  only on a manual check or update.
- Tray mode (M12, **off by default**, explained before it is first switched on): while on and not paused, even
  with the window closed, 4 small pings every 30 s to the router and to the public server from Settings
  (1.1.1.1 by default); every 2 minutes the drives and battery are read locally. Nothing else leaves the computer.
- Fixes (M11): a fix runs one local command; it makes no outbound connection of its own.
- Disk health, Battery (M8), Storage and Startup apps (M9) send nothing: they only ask this computer (and a
  smartctl the owner installed). M9 added no outbound connection. Benchmark and Health report (M10) send nothing.
