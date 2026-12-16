#!/usr/bin/env python3
# usrp_pcap_level.py - prints, once per second, the audio peak and the level of a tone in USRP audio.
# Two inputs:
#   --listen PORT   receive the USRP packets that an Asterisk USRP channel sends to 127.0.0.1:PORT (for the
#                   test node in tools/usrp_testnode.rpt: --listen 34090). Runs until Ctrl-C. No root needed.
#   <capture.pcap>  read a tcpdump capture instead, for example
#                   tcpdump -i any -w /tmp/usrp.pcap udp port <LocalPort> or udp port <GatewayPort>
#                   (one line per second and per direction).
# --tone HZ measures the level at that frequency only (searched +/-3 Hz in 0.1 Hz steps). Give --tone twice
# (for example --tone 504 --tone 2016) for two tones. Without --tone it locks onto the strongest tone near its
# own frequency estimate (fine for one clean tone, wrong for DTMF or two tones).
# tone-amp is the tone's amplitude in sample units (a 9600-peak sine reads 9600).
# Pcap framing handled: Ethernet, Linux cooked (SLL / SLL2, used by -i any), loopback, raw IP.
import struct, sys, math, cmath, collections, socket, time

args, tones_fixed, path, listen = sys.argv[1:], [], None, None
bad = False
while args:
    a = args.pop(0)
    if a in ('-h', '--help'): bad = True; break
    elif a == '--tone' and args:
        try: tones_fixed.append(float(args.pop(0)))
        except ValueError: bad = True; break
    elif a == '--listen' and args:
        try: listen = int(args.pop(0))
        except ValueError: bad = True; break
    elif path is None and not a.startswith('--'): path = a
    else: bad = True; break
if bad or (path is None) == (listen is None):
    print('usage: python3 usrp_pcap_level.py [--tone HZ [--tone HZ ...]] (--listen PORT | <capture.pcap>)')
    sys.exit(1)

def dft_amp(buf, ff):
    w = cmath.exp(-2j * math.pi * ff / 8000.0); z = 1 + 0j; s = 0j
    for x in buf:
        s += x * z; z *= w
    return 2 * abs(s) / len(buf)

def tone(buf, fixed=None):
    n = len(buf)
    if fixed is not None: f0, span = fixed, 30
    else:
        zc = sum(1 for i in range(1, n) if (buf[i-1] < 0) != (buf[i] < 0)); f0, span = zc * 8000.0 / (2 * n), 40
    # coarse 0.5 Hz search, then 0.1 Hz around the best coarse point
    best = max(((dft_amp(buf, f0 + k * 0.1), f0 + k * 0.1) for k in range(-span, span + 1, 5)))
    fine = [best[1] + k * 0.1 for k in range(-4, 5) if abs(best[1] + k * 0.1 - f0) <= span * 0.1 + 1e-9]
    return max([best] + [(dft_amp(buf, ff), ff) for ff in fine])

def audio(p):
    if len(p) <= 32 or p[:4] != b'USRP': return None
    if struct.unpack('>I', p[20:24])[0] != 0: return None
    k = (len(p) - 32) // 2
    return struct.unpack('<%dh' % k, p[32:32 + 2 * k])

def header():
    cols = "".join("   tone-Hz  tone-amp" for _ in (tones_fixed or [None]))
    if listen is None: print(" second      direction                         peak" + cols)
    else: print(" second    peak" + cols)

def line(prefix, b):
    s = prefix + " %6d" % max(abs(x) for x in b)
    for fx in (tones_fixed or [None]):
        amp, f = tone(b, fx)
        s += "  %7.1f  %8.1f" % (f, amp)
    print(s, flush=True)

if listen is not None:
    sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sk.bind(('127.0.0.1', listen))
    sk.settimeout(0.5)
    header()
    cur, buf = None, []
    try:
        while True:
            try: p = sk.recv(2048)
            except socket.timeout: p = None
            now = int(time.time())
            if cur is not None and now != cur:
                if len(buf) >= 400: line(" %6d" % (cur % 100000), buf)
                buf = []
            cur = now
            if p:
                s = audio(p)
                if s: buf += s
    except KeyboardInterrupt:
        pass
    sys.exit(0)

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

bins = collections.defaultdict(list)
for ts, lt, d in frames(path):
    ip = ip_payload(lt, d)
    if not ip or (ip[0] >> 4) != 4 or ip[9] != 17: continue
    ihl = (ip[0] & 15) * 4; udp = ip[ihl:]
    sport, dport = struct.unpack('>HH', udp[:4])
    s = audio(udp[8:])
    if not s: continue
    bins[('%s:%d -> :%d' % ('.'.join(map(str, ip[12:16])), sport, dport), int(ts))] += s
header()
for (dirn, sec) in sorted(bins, key=lambda k: (k[1], k[0])):
    b = bins[(dirn, sec)]
    if len(b) < 400: continue
    line(" %6d  %-36s" % (sec % 100000, dirn), b)
