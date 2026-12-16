# Health Multitool: safe fixes, Windows check list

For the owner, on the Windows PC, with the version that adds **Fixes** to the DNS page. None of these fixes has ever
run for real: the tests only used a pretend computer. This list is how to try each one safely, what you should see, and
how to put things back by hand if the app ever can't. Mac: section K of [MAC-CHECKLIST.md](MAC-CHECKLIST.md). How it
works: [FIXES.md](FIXES.md).

**Privacy:** never paste your IP or DNS addresses, adapter names that identify you, or your user name into GitHub.
Describe instead ("my old manual DNS came back").

## 0. Before you start: write down your DNS setting

1. Open **Settings → Network & internet →** your connection (**Ethernet** or **Wi-Fi → your network's properties**).
2. Find **DNS server assignment**. Write down exactly what it says: **Automatic (DHCP)**, or **Manual** with the IPv4
   and IPv6 addresses listed. Take a photo of it. This is your way back if anything goes wrong.
3. Optional, read-only check in PowerShell (shows the addresses in use now; changes nothing):

```powershell
Get-DnsClientServerAddress | Where-Object ServerAddresses | Format-Table InterfaceAlias, AddressFamily, ServerAddresses
```

## 1. Clear the DNS cache (no permission prompt)

1. Open the app → **DNS** page → **Fixes** → **Clear DNS cache…**
2. **Expect:** a window titled "Clear the DNS cache" that explains it, says "Nothing to undo" and "This needs no
   permission prompt". **Cancel** has the focus: press **Enter** now. **Expect:** the window closes and nothing happened
   (Recent fixes is unchanged).
3. Open it again and click **Clear the cache**. **Expect:** no Windows prompt at all, then "DNS cache cleared." Close.
   Recent fixes shows "Cleared the DNS cache · Done" with **no** Undo button.

## 2. Switch the DNS server (one UAC prompt)

1. **Fixes → Switch DNS server…** **Expect:** four choices (Cloudflare is picked unless you already use it), and below:
   *Network* = your connection's name, *Now* = what you wrote down in step 0, *After* = the chosen service's addresses.
   If *Now* does not match your note, stop and report it.
2. Press **Esc**. **Expect:** the window closes, nothing changes, no prompt.
3. Open it again, choose **Another server**, type `1.1.1.1; calc` → **Expect:** a red "is not an IP address" line and a
   greyed-out **Switch DNS** button. Clear the box.
4. Choose **Cloudflare** and click **Switch DNS**. **Expect:** the window says "Waiting for your permission in the
   Windows prompt…" and a **User Account Control** prompt appears. It should name **Windows PowerShell**, publisher
   **Microsoft Windows** (verified). Click **Show more details** if you like: the command line holds only
   `Get-DnsClientServerAddress …` / `Set-DnsClientServerAddress …` with your adapter's **number** and the addresses.
5. First click **No** in the prompt. **Expect:** "Nothing was changed. You did not give permission, so nothing ran."
   Recent fixes gets no new line. Your Settings page still shows your old setting.
6. Do step 4 again and click **Yes**. **Expect:** within a few seconds "DNS switched. Now: Cloudflare: 1.1.1.1, 1.0.0.1".
   No black console window should appear. Check Settings → DNS server assignment: **Manual**, 1.1.1.1 / 1.0.0.1 (and
   the Cloudflare IPv6 addresses if your connection has IPv6). Open a few websites: they should work as before.
7. Recent fixes: "Switched DNS to Cloudflare · Done" with an **Undo** button.

## 3. Undo (one more UAC prompt), also after a restart

1. Close the app completely and start it again. DNS page → Recent fixes still shows the switch with **Undo**.
2. Click **Undo**. **Expect:** "Undo: put the DNS setting back", *Now* = Cloudflare, *After* = exactly your note from
   step 0 (for example "Automatic (from your router)").
3. Click **Put it back**, then **Yes** in the UAC prompt. **Expect:** "Your old DNS setting is back." Settings shows
   exactly what you wrote down (Automatic again, or your own manual addresses). Recent fixes shows the switch as
   "Undone" and a new line "Put DNS back to …".
4. Optional, "changed meanwhile": switch to Google with the app, then change DNS by hand in Settings to something else,
   then click Undo in the app. **Expect:** a "Careful: this setting changed after that fix…" warning before you confirm.
   Cancel it and put your setting back by hand (or confirm, to see it work).

## 4. Renew the IP address (one UAC prompt; a short drop)

1. **Fixes → Renew IP address…** **Expect:** it explains that your connection may drop for a few seconds and that it
   can't be undone, only repeated. If your address is set by hand it says there is nothing to renew (fine).
2. Click **Renew address**, then **Yes** in the UAC prompt (again Windows PowerShell, Microsoft Windows). **Expect:**
   "Checking that it worked…" then "IP address renewed." within about 30 seconds. A download running at the time may
   pause briefly.
3. Recent fixes: "Renewed the IP address · Done", no Undo.

## 5. Slow internet (wizard)

After a check whose verdict points at DNS, a **Switch DNS server…** button appears under "What to do"; at the router or
the internet, **Renew IP address…**. They open the same windows as above. (Hard to force: only check if it happens.)

## If something goes wrong

- The app says "The fix did not work, so your old setting was put back": compare Settings with your note.
- It says "…could not be put back", or the internet stops working after a DNS switch: use **Undo** in Recent fixes. If
  that fails too, put it back by hand: **Settings → Network & internet → your connection → DNS server assignment →
  Edit** → choose **Automatic (DHCP)**, or **Manual** with the addresses from your note → **Save**.
- Send back: which step, what the window said (a screenshot with addresses covered), what the UAC prompt named, and what
  Settings showed before and after.
