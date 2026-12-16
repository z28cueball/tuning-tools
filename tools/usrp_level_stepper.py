#!/usr/bin/env python3
"""usrp_level_stepper.py - PROTOTYPE. Stands in for HamVOIP on one MMDVMHost [FM Network] USRP link,
so TX levels can be stepped live (no MMDVMHost restart per step) while you watch the carrier on an SDR.

Convention: a 1004 Hz tone at 9600 peak = the node's target deviation (4.0 kHz wide/unknown, 2.5 kHz
narrow). The Bessel-null tone is 5795 peak (wide) or 9271 peak (narrow) = 9600 x 2.405 x 1004 / target.

  tx : sends a 1004 Hz tone to MMDVMHost in fine steps (default 0.25 dB, +/-3 dB) around the null
       amplitude (--null-amp, default 5795; narrow node: --null-amp 9271), stepping automatically or with
       + / - keys. For each step it prints the TXAudioGain that would make the single null tone null:
           NEW_GAIN = INI_GAIN x STEP_AMP / NULL_AMP
       (deviation is proportional to INI_GAIN x peak; the null seen at STEP_AMP needs NEW_GAIN x NULL_AMP
       to equal INI_GAIN x STEP_AMP. A null above the null amplitude means the gain must go UP.)
       MMDVMHost multiplies network audio by TXAudioGain first (FMControl.cpp:159), then pre-emphasis,
       so scaling the tone is the same as scaling the gain. A warning is printed when the value reaching
       the 12-bit packing would be >= 1.0, which wraps (FMControl.cpp:166); the pre-emphasis gain at the
       tone frequency is computed from the filter coefficients (FMControl.cpp:51).
  rx : receives what MMDVMHost sends toward HamVOIP, prints peak / tone level, and the RXAudioGain that
       would put that tone at the target peak (default 9600). new RXAudioGain = old x target / measured.

Requirement: MMDVMHost only accepts USRP packets whose source IP AND port equal [FM Network]
GatewayAddress:GatewayPort (FMNetwork.cpp:370), so this program binds that address and port. HamVOIP's
chan_usrp for that node normally holds it, so Asterisk on that Pi has to be stopped (your usual method)
while this runs, and started again afterwards. Nothing else changes; MMDVM.ini is not touched.
Python 3 standard library only (whether the HamVOIP Pi has Python 3 is not known; check first).
Nothing is left running when it exits (Ctrl-C or q stops it; an unkey packet is sent).

examples (<...> = LocalAddress:LocalPort and GatewayAddress:GatewayPort from [FM Network]; gains are examples):
  python3 usrp_level_stepper.py tx --mmdvm <LocalAddress>:<LocalPort> --bind <GatewayAddress>:<GatewayPort> --ini-gain 0.538
  python3 usrp_level_stepper.py tx --mmdvm <LocalAddress>:<LocalPort> --bind <GatewayAddress>:<GatewayPort> --ini-gain 0.516 --null-amp 9271 --interactive
  python3 usrp_level_stepper.py rx --bind <GatewayAddress>:<GatewayPort> --ini-gain 1.0
"""
import argparse, cmath, math, select, socket, struct, sys, time

REF_PEAK   = 9600       # 1004 Hz peak that equals the node's target deviation (rx default target peak)
NULL_WIDE  = 5795       # 9600 x 2.405 x 1004 / 4000 (tones/ref-wide-1004Hz-5795.sln)
NULL_NARROW = 9271      # 9600 x 2.405 x 1004 / 2500 (tones/ref-narrow-1004Hz-9271.sln)
FRAME_N    = 160        # samples per USRP voice packet = 20 ms at 8 kHz (chan_usrp.h:48)
HDR_FMT    = '>4sIIIIIII'   # USRP header: eye, seq, memory, keyup, talkgroup, type, mpxid, reserved (chan_usrp.h:53-62)
# MMDVMHost pre-emphasis, 8 kHz: (b0 + b1 z^-1) / (1 + a1 z^-1), FMControl.cpp:51 (a0 = 1, b2 = a2 = 0)
PRE_B0, PRE_B1, PRE_A1 = 8.315375384336983, -7.03334621603483, 0.282029168302153

def pre_gain(freq):
    """Linear gain of MMDVMHost's pre-emphasis filter at freq Hz (4.948 at 1004 Hz, 5.124 at 1039.5 Hz)."""
    z = cmath.exp(-2j * math.pi * freq / 8000.0)
    return abs((PRE_B0 + PRE_B1 * z) / (1.0 + PRE_A1 * z))

def hostport(s):
    h, p = s.rsplit(':', 1); return (h, int(p))

def usrp_packet(seq, keyup, samples):
    hdr = struct.pack(HDR_FMT, b'USRP', seq, 0, 1 if keyup else 0, 0, 0, 0, 0)
    return hdr + struct.pack('<%dh' % len(samples), *samples)   # audio is little-endian int16 (FMNetwork.cpp:432/458)

def step_list(a):
    if a.steps:
        return [float(x) for x in a.steps.split(',')]
    if a.start or a.stop:      # explicit geometric range instead of the fine ladder around the null
        lo, hi = a.start or a.null_amp, a.stop or a.null_amp
        amps, v = [], lo
        while v <= hi * 1.0001:
            amps.append(round(v)); v *= 10 ** (a.step_db / 20.0)
        return amps
    n = int(round(a.span_db / a.step_db))
    return [round(a.null_amp * 10 ** (k * a.step_db / 20.0)) for k in range(-n, n + 1)]

def run_tx(a):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(hostport(a.bind)); dst = hostport(a.mmdvm)
    amps = step_list(a)
    pre = pre_gain(a.freq) if a.preemph else 1.0
    print("TX tone %s Hz -> MMDVMHost %s, from %s; ini TXAudioGain=%s; "
          "null amplitude %.0f; pre-emphasis gain at %s Hz = %.3f" % (a.freq, a.mmdvm, a.bind, a.ini_gain, a.null_amp, a.freq, pre))
    print("Interactive keys (type then Enter): + / - = one step up/down, p = pause/resume, q = quit")
    print(" step   peak   dB-vs-null   equivalent-TXAudioGain   12bit-load (>=1.0 wraps)")
    seq, n, idx, paused = 0, 0, 0, False
    t_next = time.time(); t_step = time.time()
    def show():
        amp = amps[idx]; eq = a.ini_gain * amp / a.null_amp      # NEW_GAIN = INI_GAIN x STEP_AMP / NULL_AMP
        load = amp * a.ini_gain * pre / 65536.0    # |float| reaching FMControl.cpp:166 (network audio is int16/65536); >=1.0 wraps
        warn = '  <-- WRAPS in MMDVMHost (FMControl.cpp:166)' if load >= 1.0 else ''
        print(" %4d  %6.0f   %+6.2f      %8.3f                 %5.2f%s" % (idx+1, amp, 20*math.log10(amp/a.null_amp), eq, load, warn), flush=True)
    show()
    try:
        while True:
            r, _, _ = select.select([sys.stdin], [], [], 0) if sys.stdin.isatty() or a.interactive else ([], [], [])
            if r:
                c = sys.stdin.readline().strip()
                if c == 'q': break
                if c == '+' and idx < len(amps) - 1: idx += 1; show()
                if c == '-' and idx > 0: idx -= 1; show()
                if c == 'p': paused = not paused; print('paused' if paused else 'resumed', flush=True)
            if not a.interactive and time.time() - t_step >= a.dwell:
                if idx >= len(amps) - 1: break
                idx += 1; t_step = time.time(); show()
            now = time.time()
            if now < t_next:
                time.sleep(min(0.005, t_next - now)); continue
            t_next += FRAME_N / 8000.0
            if paused:
                continue
            amp = min(amps[idx], 32767)
            s = [int(round(amp * math.sin(2 * math.pi * a.freq * (n + i) / 8000.0))) for i in range(FRAME_N)]
            n += FRAME_N
            sock.sendto(usrp_packet(seq, True, s), dst); seq += 1
    except KeyboardInterrupt:
        pass
    sock.sendto(usrp_packet(seq, False, [0] * FRAME_N), dst)   # unkey (MMDVMHost ignores keyup, ends on underrun)
    print("done; unkey sent")

def run_rx(a):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(hostport(a.bind))
    print("RX listening on %s; ini RXAudioGain=%s; target peak %s" % (a.bind, a.ini_gain, a.target))
    print(" time   pkts  peak   tone-Hz  tone-amp  suggested-RXAudioGain")
    buf, pk, t0 = [], 0, time.time()
    try:
        while True:
            r, _, _ = select.select([sock], [], [], 0.1)
            if r:
                d, src = sock.recvfrom(2048)
                if len(d) >= 32 and d[:4] == b'USRP':
                    typ = struct.unpack('>I', d[20:24])[0]
                    if typ == 0 and len(d) > 32:
                        buf += struct.unpack('<%dh' % ((len(d) - 32) // 2), d[32:32 + ((len(d) - 32) // 2) * 2]); pk += 1
            if time.time() - t0 >= a.interval:
                if len(buf) >= 200:
                    n = len(buf); peak = max(abs(x) for x in buf)
                    zc = sum(1 for i in range(1, n) if (buf[i-1] < 0) != (buf[i] < 0))
                    f = zc * 8000.0 / (2 * n)
                    amp, best_f = 0.0, f
                    for k in range(-40, 41):          # refine around the zero-crossing estimate
                        ff = f + k * 0.1
                        re = sum(x * math.cos(2*math.pi*ff*i/8000.0) for i, x in enumerate(buf))
                        im = sum(x * math.sin(2*math.pi*ff*i/8000.0) for i, x in enumerate(buf))
                        v = 2 * math.hypot(re, im) / n
                        if v > amp: amp, best_f = v, ff
                    f = best_f
                    sug = a.ini_gain * a.target / amp if amp > 0 else float('nan')
                    print(" %6.1f %4d %6d  %7.1f  %8.1f   %7.3f" % (time.time()%1000, pk, peak, f, amp, sug), flush=True)
                buf, pk, t0 = [], 0, time.time()
    except KeyboardInterrupt:
        print("stopped")

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
sp = ap.add_subparsers(dest='cmd')
t = sp.add_parser('tx', help='send stepped tone to MMDVMHost (default: 0.25 dB steps, +/-3 dB around the null amplitude)')
t.add_argument('--mmdvm', required=True, help='MMDVMHost [FM Network] LocalAddress:LocalPort')
t.add_argument('--bind', required=True, help='MMDVMHost [FM Network] GatewayAddress:GatewayPort')
t.add_argument('--freq', type=float, default=1004.0, help='tone Hz (default 1004)')
t.add_argument('--ini-gain', type=float, default=1.0, help='TXAudioGain currently in MMDVM.ini')
t.add_argument('--preemph', type=int, default=1, help='PreEmphasis currently in MMDVM.ini (for the wrap warning)')
t.add_argument('--null-amp', type=float, default=NULL_WIDE, help='null tone peak: 5795 wide/unknown (default), 9271 narrow')
t.add_argument('--span-db', type=float, default=3.0, help='+/- range around the null amplitude (default 3 dB)')
t.add_argument('--step-db', type=float, default=0.25, help='step size (default 0.25 dB)')
t.add_argument('--start', type=float, default=0.0, help='instead of the fine ladder: first peak of a geometric range')
t.add_argument('--stop', type=float, default=0.0, help='instead of the fine ladder: last peak of a geometric range')
t.add_argument('--steps', default='', help='explicit comma list of peak amplitudes (overrides everything above)')
t.add_argument('--dwell', type=float, default=4.0, help='seconds per step in automatic mode')
t.add_argument('--interactive', action='store_true', help='step only on + / - keys')
r = sp.add_parser('rx', help='receive MMDVMHost audio toward HamVOIP and print the level')
r.add_argument('--bind', required=True, help='MMDVMHost [FM Network] GatewayAddress:GatewayPort')
r.add_argument('--ini-gain', type=float, default=1.0, help='RXAudioGain currently in MMDVM.ini')
r.add_argument('--target', type=float, default=REF_PEAK, help='target peak (default 9600)')
r.add_argument('--interval', type=float, default=1.0)
a = ap.parse_args()
if a.cmd is None: ap.error('the following arguments are required: cmd')
run_tx(a) if a.cmd == 'tx' else run_rx(a)
