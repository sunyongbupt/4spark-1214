#!/usr/bin/env python3
"""Gateway-only allow-listed snapshot; GET /, /api/stats, /health; no credentials."""
import argparse
import contextlib
import datetime as dt
import io
import json
import pathlib
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request


def utc_now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def make_url(base, route):
    remote = urllib.parse.urlsplit(base)
    if remote.scheme not in ("http", "https") or not remote.hostname:
        raise ValueError("HTTP(S) URL required")
    if remote.username or remote.password or remote.fragment:
        raise ValueError("base must not carry credentials or fragment")
    return urllib.parse.urlunsplit((remote.scheme, remote.netloc, route, "", ""))


def read_public(base, route, timeout):
    result = {"route": route}
    try:
        req = urllib.request.Request(make_url(base, route), method="GET",
                                     headers={"User-Agent": "4spark-1214-readonly/1"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result["status"] = response.status
            body = response.read(512_000)
        if route in ("/", "/api/stats"):
            with contextlib.redirect_stderr(io.StringIO()):
                try:
                    result["json"] = json.loads(body)
                except (ValueError, UnicodeError):
                    result["html_bytes"] = len(body)
    except urllib.error.HTTPError as error:
        result["status"] = error.code
    except (urllib.error.URLError, TimeoutError):
        result["status"] = None
        result["error"] = "request failed"
    return result


def summarize(probe):
    if not isinstance(probe.get("json"), dict):
        return probe
    raw = probe["json"]
    node_fields = ("ts", "host", "role", "ok", "stale", "mem_total", "mem_avail", "mem_used",
                   "gpu_used", "gpu_util", "temp", "power", "load1", "load5", "disk_used",
                   "disk_total", "uptime_s", "containers")
    nodes = []
    for node in raw.get("nodes", []):
        if not isinstance(node, dict):
            continue
        safe = {k: node.get(k) for k in node_fields}
        if isinstance(safe["containers"], list):
            safe["containers"] = [s[:120] for s in safe["containers"] if isinstance(s, str)
                                  and all(x.isascii() and (x.isalnum() or x in ".-_| ,()") for x in s)][:8]
        nodes.append(safe)
    engine_fields = ("healthy", "running", "queued", "token_usage", "gen_throughput",
                     "cache_hit_rate", "model", "max_total_tokens", "output_tps", "output_window_s", "window_s")
    result = {"status": probe.get("status"), "json": {"ts": raw.get("ts"), "nodes": nodes}}
    if isinstance(raw.get("engine"), dict):
        result["json"]["engine"] = {k: raw["engine"].get(k) for k in engine_fields}
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://10.29.234.90:8890", help="gateway base URL without path")
    parser.add_argument("--output", required=True, help="new or empty JSON file for summary")
    parser.add_argument("--timeout", type=float, default=10.0)
    args = parser.parse_args(argv)
    if not 0 < args.timeout <= 60:
        parser.error("--timeout must be between 0 and 60 seconds")
    target = pathlib.Path(args.output)
    if target.exists() and (not target.is_file() or target.stat().st_size):
        parser.error("refusing to overwrite an existing snapshot; choose another path")
    public = {r: summarize(read_public(args.url, r, args.timeout)) for r in ("/api/stats", "/", "/health")}
    try:
        document = {"snapshot_started_utc": utc_now(), "gateway": make_url(args.url, "/"),
                    "method": "unauthenticated read-only GET; no engine inference calls",
                    "observations": public, "snapshot_finished_utc": utc_now()}
        output_dir = target.resolve().parent
        output_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", prefix=".probe-", suffix=".tmp",
                                         dir=str(output_dir), delete=False) as handle:
            temporary = pathlib.Path(handle.name)
            json.dump(document, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
        try:
            with target.open("x", encoding="utf-8"):
                pass
        except FileExistsError:
            if not target.is_file() or target.stat().st_size:
                temporary.unlink(missing_ok=True)
                raise
        try:
            temporary.replace(target)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    except (OSError, ValueError) as exc:
        print(f"snapshot=failed: {type(exc).__name__}", file=sys.stderr)
        return 1
    valid = (public["/api/stats"].get("status") == 200 and public["/health"].get("status") == 200
             and bool(public["/api/stats"].get("json", {}).get("nodes")))
    print(f"snapshot={'complete' if valid else 'incomplete'}; file={target.resolve()}")
    return 0 if valid else 2


if __name__ == "__main__":
    sys.exit(main())
