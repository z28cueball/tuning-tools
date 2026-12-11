#!/usr/bin/env python3
# usrp_pcap_level.py - Reads a tcpdump capture of a USRP link and prints, once per
# second and per direction, the audio peak and the level of a tone.
# Passive: capture with tcpdump while things run normally, nothing has to be stopped.
#   capture example (on either Pi):  tcpdump -i any -w /tmp/usrp.pcap udp port 34042 or udp port 32042
#   then:                            python3 usrp_pcap_level.py [--tone HZ [--tone HZ ...]] /tmp/usrp.pcap
# Without --tone it locks onto the strongest tone near its own frequency estimate (fine for one
# clean tone such as 1004 Hz; it is wrong for DTMF or for two tones at once).
# With --tone HZ it measures the level at that frequency only (it searches +/-3 Hz around HZ, in
# 0.1 Hz steps, so a source a little off its nominal frequency is still read). Give --tone twice
# (for example --tone 504 --tone 2016) to read both tones of tones/two-tone-alt-504-2016-1600.sln;
# one column pair is printed per tone. Handles classic pcap with Ethernet, Linux "cooked" (SLL / SLL2,
# used by -i any) or loopback framing.
import struct, sys, math, collections

args, tones_fixed, path = sys.argv[1:], [], None
while args:
    a = args.pop(0)
    if a in ('-h', '--help'): path = None; break
    elif a == '--tone' and args:
        try: tones_fixed.append(float(args.pop(0)))
        except ValueError: path = None; break
    elif path is None and not a.startswith('--'): path = a
    else: path = None; break
if path is None:
    print('usage: python3 usrp_pcap_level.py [--tone HZ [--tone HZ ...]] <capture.pcap>   (see the comments at the top of this file for the tcpdump command)')
    sys.exit(1)

def frames(path):
    f = open(path, 'rb'); gh = f.read(24)
    magic = struct.unpack('<I', gh[:4])[0]
    e = '<' if magic in (0xa1b2c3d4, 0xa1b23c4d) else '>'
    linktype = struct.unpack(e + 'I', gh[20:24])[0]
    while True:
        h = f.read(16)
        if len(h) < 16: return
        ts, tus, incl, orig = struct.unpack(e + 'IIII', h)
        yield ts + tus / 1e6, linktype, f.read(incl)

def ip_payload(linktype, d):
    if linktype == 1: off = 14            # Ethernet
    elif linktype == 113: off = 16        # Linux SLL
    elif linktype == 276: off = 20        # Linux SLL2
    elif linktype in (0, 108): off = 4    # BSD loopback / null
    elif linktype == 101: off = 0         # raw IP
    else: return None
    return d[off:]

def tone(buf, fixed=None):
    n = len(buf); zc = sum(1 for i in range(1, n) if (buf[i-1] < 0) != (buf[i] < 0)); f0 = zc * 8000.0 / (2 * n)
    if fixed is not None: f0 = fixed
    best = (0.0, f0)
    for k in range(-30 if fixed is not None else -40, 31 if fixed is not None else 41):
        ff = f0 + k * 0.1
        re = sum(x * math.cos(2*math.pi*ff*i/8000.0) for i, x in enumerate(buf))
        im = sum(x * math.sin(2*math.pi*ff*i/8000.0) for i, x in enumerate(buf))
        v = 2 * math.hypot(re, im) / n
        if v > best[0]: best = (v, ff)
    return best

bins = collections.defaultdict(list)
for ts, lt, d in frames(path):
    ip = ip_payload(lt, d)
    if not ip or (ip[0] >> 4) != 4 or ip[9] != 17: continue
    ihl = (ip[0] & 15) * 4; udp = ip[ihl:]
    sport, dport = struct.unpack('>HH', udp[:4]); p = udp[8:]
    if len(p) < 32 or p[:4] != b'USRP': continue
    if struct.unpack('>I', p[20:24])[0] != 0 or len(p) <= 32: continue
    s = struct.unpack('<%dh' % ((len(p) - 32) // 2), p[32:32 + ((len(p) - 32) // 2) * 2])
    key = ('%s:%d -> :%d' % ('.'.join(map(str, ip[12:16])), sport, dport), int(ts))
    bins[key] += s
if tones_fixed:
    print(" second      direction                         peak" + "".join("   tone-Hz  tone-amp" for _ in tones_fixed))
else:
    print(" second      direction                         peak   tone-Hz  tone-amp")
for (dirn, sec) in sorted(bins, key=lambda k: (k[1], k[0])):
    b = bins[(dirn, sec)]
    if len(b) < 400: continue
    line = f" {sec % 100000:6d}  {dirn:36s} {max(abs(x) for x in b):6d}"
    for fx in (tones_fixed or [None]):
        amp, f = tone(b, fx)
        line += f"  {f:7.1f}  {amp:8.1f}"
    print(line)
