#!/usr/bin/env python3
"""Watch a Watchtower farm from a terminal and note every time a printer goes offline.

It asks Watchtower's public API for the printer list every few seconds (the same call
MakeReady makes) and writes a line whenever something changes:

    a printer goes offline or comes back, and how long it was gone;
    several printers drop in the same check (points at Watchtower or the network,
      not at one printer);
    Watchtower itself doesn't answer, answers with an error, or answers slowly.

Give it a printer's address and it also checks, at the moment Watchtower reports that
printer offline, whether the printer still answers on the network from this computer.
That separates "the printer fell off the network" from "Watchtower lost a printer that
is still there".

Needs only Python 3. Nothing is changed on Watchtower or the printers: it only reads.

    export WATCHTOWER_URL=192.168.1.50:8443
    export WATCHTOWER_API_KEY=wt_...           # or leave it out and be asked for it
    python3 watchtower-monitor.py --printer P1S-1=192.168.1.61 --printer P1S-2=192.168.1.62

    python3 watchtower-monitor.py --config /path/to/makeready/config.json

Stop it with Ctrl-C for a summary. Everything is also appended to watchtower-monitor.log.
"""
import argparse
import getpass
import json
import os
import socket
import ssl
import statistics
import sys
import time
import urllib.error
import urllib.request


def base_url(text):
    """'192.168.1.50', '192.168.1.50:8443' or a full URL -> the public API's base URL."""
    url = str(text or "").strip().rstrip("/")
    if not url:
        return ""
    if "://" not in url:
        url = "http://" + url
    if "/api/" not in url:
        url += "/api/public/v1"
    return url


def stamp(t=None):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


def span(seconds):
    seconds = int(round(seconds))
    if seconds < 60:
        return "%ds" % seconds
    if seconds < 3600:
        return "%dm %02ds" % divmod(seconds, 60)
    return "%dh %02dm" % divmod(seconds // 60, 60)


def answers(host, port, timeout=3):
    """Whether something accepts a connection at host:port from this computer."""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser(description="Log when Watchtower's printers go offline.")
    ap.add_argument("--config", help="MakeReady's config.json, for the address and key")
    ap.add_argument("--every", type=float, default=5, help="seconds between checks (default 5)")
    ap.add_argument("--slow", type=float, default=2, help="note answers slower than this many "
                    "seconds (default 2)")
    ap.add_argument("--printer", action="append", default=[], metavar="NAME=ADDRESS",
                    help="a printer's network address, to test it directly when it drops; "
                         "repeat for each printer")
    ap.add_argument("--port", type=int, default=8883, help="port to test on the printers "
                    "(default 8883, a Bambu printer's local connection)")
    ap.add_argument("--log", default="watchtower-monitor.log", help="file to append to")
    ap.add_argument("--insecure", action="store_true", help="skip HTTPS certificate checks")
    args = ap.parse_args()

    cfg = {}
    if args.config:
        with open(args.config, encoding="utf-8") as f:
            cfg = json.load(f)
    url = base_url(os.environ.get("WATCHTOWER_URL") or cfg.get("WATCHTOWER_URL"))
    key = os.environ.get("WATCHTOWER_API_KEY") or cfg.get("WATCHTOWER_API_KEY") or ""
    if not url:
        url = base_url(input("Watchtower address: "))
    if not key:
        key = getpass.getpass("Watchtower API key (not shown): ").strip()
    if not url or not key:
        sys.exit("Need the Watchtower address and an API key.")
    hosts = {}
    for item in args.printer:
        name, _, host = item.partition("=")
        if not name.strip() or not host.strip():
            sys.exit("--printer wants NAME=ADDRESS, e.g. --printer P1S-1=192.168.1.61")
        hosts[name.strip()] = host.strip()
    ctx = ssl.create_default_context()
    if args.insecure or str(cfg.get("WATCHTOWER_INSECURE", "")).lower() in ("1", "true", "yes"):
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    elif cfg.get("WATCHTOWER_CA"):
        ctx.load_verify_locations(cfg["WATCHTOWER_CA"])

    out = open(args.log, "a", encoding="utf-8")

    def say(text, t=None):
        line = "%s  %s" % (stamp(t), text)
        print(line, flush=True)
        out.write(line + "\n")
        out.flush()

    def fetch():
        """(printers, error, seconds). printers is None when Watchtower gave no list."""
        req = urllib.request.Request(url + "/printers", headers={
            "Authorization": "Bearer " + key, "Accept": "application/json"})
        began = time.time()
        try:
            with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
                body = json.loads(r.read())
        except urllib.error.HTTPError as e:
            hint = " (check the API key)" if e.code in (401, 403) else ""
            return None, "Watchtower answered %d %s%s" % (e.code, e.reason, hint), time.time() - began
        except Exception as e:
            return None, "no answer (%s)" % (getattr(e, "reason", None) or e), time.time() - began
        data = body.get("data") if isinstance(body, dict) else body
        found = data.get("printers") if isinstance(data, dict) else data
        if not isinstance(found, list):
            return None, "Watchtower's answer had no printer list", time.time() - began
        return [p for p in found if isinstance(p, dict) and p.get("name")], "", time.time() - began

    say("Watching %s every %gs. Ctrl-C to stop and summarise." % (url, args.every))
    if hosts:
        say("Will test directly: " + ", ".join("%s (%s:%d)" % (n, h, args.port)
                                               for n, h in sorted(hosts.items())))
    started = time.time()
    online = {}                 # name -> last known online state
    since = {}                  # name -> when it went offline
    drops = {}                  # name -> [number of drops, seconds offline]
    times = []                  # how long each answer took
    slow = failed = checks = together = 0
    down_since = None           # Watchtower itself not answering
    down_total = 0.0
    try:
        while True:
            began = time.time()
            printers, error, took = fetch()
            checks += 1
            if printers is None:
                failed += 1
                if down_since is None:
                    down_since = began
                    say("WATCHTOWER  %s" % error)
            else:
                if down_since is not None:
                    down_total += began - down_since
                    say("WATCHTOWER  answering again after %s" % span(began - down_since))
                    down_since = None
                times.append(took)
                if took > args.slow:
                    slow += 1
                    say("SLOW        Watchtower took %.1fs to answer" % took)
                gone = []
                for p in printers:
                    name, now = str(p["name"]), bool(p.get("online"))
                    before = online.get(name)
                    online[name] = now
                    if before is None:
                        if not now:
                            since[name] = began
                            say("OFFLINE     %s (already offline when this started)" % name)
                        continue
                    if before and not now:
                        gone.append(name)
                        since[name] = began
                        drops.setdefault(name, [0, 0.0])[0] += 1
                        note = ""
                        if name in hosts:
                            there = answers(hosts[name], args.port)
                            note = ("  -> still answers on the network from here: Watchtower "
                                    "lost it" if there else
                                    "  -> does not answer on the network from here either: "
                                    "the printer or its network")
                        state = p.get("state")
                        say("OFFLINE     %s%s%s" % (name, " (was %s)" % state if state else "", note))
                    elif not before and now:
                        away = began - since.pop(name, began)
                        drops.setdefault(name, [0, 0.0])[1] += away
                        say("BACK        %s after %s" % (name, span(away)))
                if len(gone) > 1:
                    together += 1
                    say("TOGETHER    %d of %d printers dropped in the same check: %s"
                        % (len(gone), len(printers), ", ".join(sorted(gone))))
            time.sleep(max(0.5, args.every - (time.time() - began)))
    except KeyboardInterrupt:
        pass
    end = time.time()
    print()
    say("Summary of %s, %d checks:" % (span(end - started), checks))
    if down_since is not None:
        down_total += end - down_since
    say("  Watchtower: %d checks unanswered (%s in all), %d slow answers%s" % (
        failed, span(down_total), slow,
        ", typical answer %.2fs, slowest %.2fs" % (statistics.median(times), max(times))
        if times else ""))
    say("  Printers dropping together: %d times" % together)
    for name in sorted(online):
        count, away = drops.get(name, [0, 0.0])
        if name in since:
            away += end - since[name]
        say("  %-12s %d drops, offline %s%s" % (name, count, span(away),
                                                  " (offline now)" if name in since else ""))
    out.close()


if __name__ == "__main__":
    main()
