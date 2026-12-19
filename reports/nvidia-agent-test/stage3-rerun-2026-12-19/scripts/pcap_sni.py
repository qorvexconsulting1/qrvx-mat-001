#!/usr/bin/env python3
"""Summarise a pcap (Ethernet, IPv4/IPv6, TCP/UDP) without third-party packages.

For every TCP connection to port 443 it reports the TLS SNI host from the
ClientHello, first/last packet time, packets and bytes each way.
For DNS (port 53) it reports the query names. Writes JSON to stdout.
Usage: pcap_sni.py <file.pcap>
"""
import json
import socket
import struct
import sys
from collections import defaultdict
from datetime import datetime, timezone


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def sni_from_clienthello(p):
    try:
        if len(p) < 6 or p[0] != 0x16 or p[5] != 0x01:
            return None
        i = 5 + 4 + 2 + 32  # record hdr, hs hdr, version, random
        sid = p[i]; i += 1 + sid
        cs = struct.unpack("!H", p[i:i + 2])[0]; i += 2 + cs
        cm = p[i]; i += 1 + cm
        ext_end = i + 2 + struct.unpack("!H", p[i:i + 2])[0]; i += 2
        while i + 4 <= ext_end:
            et, el = struct.unpack("!HH", p[i:i + 4]); i += 4
            if et == 0:
                n = struct.unpack("!H", p[i + 3:i + 5])[0]
                return p[i + 5:i + 5 + n].decode("ascii", "replace")
            i += el
    except Exception:
        return None
    return None


def dns_qname(p):
    try:
        i, labels = 12, []
        while p[i]:
            labels.append(p[i + 1:i + 1 + p[i]].decode("ascii", "replace"))
            i += 1 + p[i]
        return ".".join(labels), (p[2] & 0x80) == 0
    except Exception:
        return None, None


def main(path):
    f = open(path, "rb")
    gh = f.read(24)
    magic = struct.unpack("<I", gh[:4])[0]
    endian = "<" if magic in (0xA1B2C3D4, 0xA1B23C4D) else ">"
    nano = magic in (0xA1B23C4D, 0x4D3CB2A1)
    linktype = struct.unpack(endian + "I", gh[20:24])[0]
    conns = {}
    dns = defaultdict(int)
    total = 0
    first = last = None
    while True:
        h = f.read(16)
        if len(h) < 16:
            break
        ts, tf, incl, _ = struct.unpack(endian + "IIII", h)
        t = ts + tf / (1e9 if nano else 1e6)
        d = f.read(incl)
        total += 1
        first = t if first is None else first
        last = t
        if linktype == 1:
            et = struct.unpack("!H", d[12:14])[0]; off = 14
            if et == 0x8100:
                et = struct.unpack("!H", d[16:18])[0]; off = 18
        elif linktype == 113:
            et = struct.unpack("!H", d[14:16])[0]; off = 16
        else:
            continue
        if et == 0x0800:
            ihl = (d[off] & 0x0F) * 4
            proto = d[off + 9]
            src, dst = socket.inet_ntop(socket.AF_INET, d[off + 12:off + 16]), socket.inet_ntop(socket.AF_INET, d[off + 16:off + 20])
            l4 = off + ihl
            iplen = struct.unpack("!H", d[off + 2:off + 4])[0]
            ipend = off + iplen
        elif et == 0x86DD:
            proto = d[off + 6]
            src, dst = socket.inet_ntop(socket.AF_INET6, d[off + 8:off + 24]), socket.inet_ntop(socket.AF_INET6, d[off + 24:off + 40])
            l4 = off + 40
            ipend = l4 + struct.unpack("!H", d[off + 4:off + 6])[0]
        else:
            continue
        if proto == 6:
            sp, dp = struct.unpack("!HH", d[l4:l4 + 4])
            doff = (d[l4 + 12] >> 4) * 4
            payload = d[l4 + doff:ipend]
            if dp == 443:
                key, out = (src, sp, dst, dp), True
            elif sp == 443:
                key, out = (dst, dp, src, sp), False
            elif 53 in (sp, dp):
                continue
            else:
                continue
            c = conns.setdefault(key, {"server": key[2], "sni": None, "first": t, "last": t,
                                       "pkts_out": 0, "pkts_in": 0, "bytes_out": 0, "bytes_in": 0})
            c["last"] = t
            if out:
                c["pkts_out"] += 1; c["bytes_out"] += len(payload)
                if c["sni"] is None and payload:
                    c["sni"] = sni_from_clienthello(payload)
            else:
                c["pkts_in"] += 1; c["bytes_in"] += len(payload)
        elif proto == 17:
            sp, dp = struct.unpack("!HH", d[l4:l4 + 4])
            if dp == 53:
                q, is_query = dns_qname(d[l4 + 8:ipend])
                if q and is_query:
                    dns[q] += 1
    by_host = defaultdict(lambda: {"connections": 0, "server_ips": set(), "first": None, "last": None,
                                    "bytes_out": 0, "bytes_in": 0})
    for c in conns.values():
        h = by_host[c["sni"] or "(no SNI seen)"]
        h["connections"] += 1
        h["server_ips"].add(c["server"])
        h["first"] = c["first"] if h["first"] is None else min(h["first"], c["first"])
        h["last"] = c["last"] if h["last"] is None else max(h["last"], c["last"])
        h["bytes_out"] += c["bytes_out"]; h["bytes_in"] += c["bytes_in"]
    out = {
        "file": path,
        "packets": total,
        "first_packet": iso(first) if first else None,
        "last_packet": iso(last) if last else None,
        "tls_443_by_sni_host": {k: {**v, "server_ips": sorted(v["server_ips"]), "first": iso(v["first"]), "last": iso(v["last"])}
                                for k, v in sorted(by_host.items(), key=lambda kv: -kv[1]["connections"])},
        "dns_queries_udp": dict(sorted(dns.items(), key=lambda kv: -kv[1])),
    }
    json.dump(out, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main(sys.argv[1])
