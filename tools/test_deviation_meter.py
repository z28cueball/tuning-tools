#!/usr/bin/env python3
# test_deviation_meter.py - live FM deviation meter for setting repeater TX audio
# levels with an RTL-SDR, without the carrier null (works with PL/CTCSS on).
#
# It reads the FM discriminator output of rtl_fm (signed 16-bit samples) and shows,
# on one line that rewrites itself:
#   tone   the frequency found for the test tone (searched within +/-2 % or +/-25 Hz
#          of --tone, whichever is wider), and its peak deviation in kHz, measured in a
#          narrow band around it, so PL and its harmonics do not affect it;
#          "peak" = the amplitude of that sine wave in Hz of deviation
#   vs     that reading in dB against the null target, 2.404826 x the MEASURED tone
#          frequency (2.414 kHz for 1004 Hz, 2.509 kHz for 1043.5 Hz)
#   PL     the CTCSS tone found (67.0-254.1 Hz) and its peak deviation
#   pk     total peak deviation of everything (tone + PL + noise), approximate
#   ofs    carrier offset from the tuned frequency
#   S/N    tone against everything else in 0-6 kHz (a signal-quality indicator)
#
# Standard library only (Python 3.9 or newer). Nothing else to install besides
# the rtl-sdr tools (rtl_fm). Network (rtl_tcp) input is not supported.
#
# Usage:
#   python3 test_deviation_meter.py --device 0 --freq 224.06M [--gain 30] [--ppm 0]
#   rtl_fm -d 0 -M fm -f 224061700 -s 48000 -l 0 -g 30 - | python3 test_deviation_meter.py --tune-offset 1700
#   python3 test_deviation_meter.py --print-cmd --freq 224.06M --gain 30
# Options: --tone HZ  --pl auto|off|HZ  --window S  --rate HZ  --tune-offset HZ  --log  -h
#
# --device starts rtl_fm itself as a child process and stops it when this script
# exits (Ctrl-C, error, or end of input); nothing is left running.
#
# Rules for the rtl_fm command when piping (checked against rtl_fm.c, Debian
# rtl-sdr 0.6.0-4): -f = transmitter frequency + 1700 Hz, matching --tune-offset
# 1700 (see TUNE_OFFSET_HZ), -M fm, -s equal to this script's --rate (48000), -l 0
# (squelch off), no -E deemp, no -E dc, no -r, no -A, no -F, no -o.

import argparse
import math
import os
import signal
import subprocess
import sys
import tempfile
import time
from array import array
from itertools import repeat
from operator import add, mul, sub

RATE = 48000          # rtl_fm -s value, Hz; the discriminator output rate
TONE_HZ = 1004.0      # test tone frequency, Hz
BESSEL_NULL = 2.404826  # first zero of J0; target deviation = BESSEL_NULL x tone
WINDOW_S = 2.0        # analysis window, seconds (readings settle this long after a change)
UPDATES_PER_S = 3     # display updates per second
PL_DETECT_HZ = 25.0   # minimum PL deviation to report a PL tone, Hz
MIN_TONE_HZ = 50.0    # below this the tone is shown as absent, Hz
PEAK_BLOCK = 4        # samples averaged before the total-peak and tone measurements
PL_RATE = 1000        # approximate sample rate used for the PL search, Hz
TUNE_OFFSET_HZ = 1700 # tune rtl_fm this far above --freq (see note below), Hz
TONE_SEARCH_PCT = 2.0 # look for the tone within +/- this % of --tone ...
TONE_SEARCH_MIN_HZ = 25.0  # ... or +/- this many Hz, whichever range is wider
TONE_TRACK_HZ = 3.0   # re-find the tone only when it moved more than this, Hz
SKIP_START_S = 1.0    # discard this much audio at the start (rtl_fm/dongle startup), s

# Why tune off-frequency: rtl_fm 0.6.0's rotate_90() negates bytes as 255 - x and
# then subtracts 127 (rtl_fm.c lines 283-301, 797-800), which leaves a small fixed
# signal of about +0.5 count on I and Q exactly at the tuned frequency. With the
# carrier sitting right on it and a tone with no PL, the tests showed the tone
# reading up to 0.7 % (0.06 dB) low; with the carrier 1.7 kHz away it is gone.
# The meter subtracts TUNE_OFFSET_HZ again, so "ofs" is still the carrier's error.

CTCSS = (67.0, 69.3, 71.9, 74.4, 77.0, 79.7, 82.5, 85.4, 88.5, 91.5, 94.8, 97.4,
         100.0, 103.5, 107.2, 110.9, 114.8, 118.8, 123.0, 127.3, 131.8, 136.5,
         141.3, 146.2, 150.0, 151.4, 156.7, 159.8, 162.2, 165.5, 167.9, 171.3,
         173.8, 177.3, 179.9, 183.5, 186.2, 189.9, 192.8, 196.6, 199.5, 203.5,
         206.5, 210.7, 213.8, 218.1, 221.3, 225.7, 229.1, 233.6, 241.8, 250.3,
         254.1)

# rtl_fm.c polar_discriminant(): count = atan2(...) / 3.14159 * 2^14, one phase
# step per output sample, so Hz per count = rate * 3.14159 / (2^15 * pi)
def hz_per_count(rate):
    return rate * 3.14159 / (32768.0 * math.pi)

def boxcar_gain(f, m, rate):
    # amplitude response of an m-sample moving sum divided by m
    x = math.pi * f / rate
    return 1.0 if x == 0 else math.sin(m * x) / (m * math.sin(x))

def chain_gain(f, rate):
    # rtl_fm's pre-demod boxcar and its one-sample phase difference each average
    # the instantaneous frequency over 1/rate s, so a tone of f Hz comes out about
    # sinc(f/rate)^2 low (-0.144 % at 1004 Hz and 48000); this undoes it. Derived
    # from rtl_fm.c and checked by test/run_tests.py; not a published figure.
    x = math.pi * f / rate
    return 1.0 if x == 0 else (math.sin(x) / x) ** 2

def flattop(n):
    a = (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368)
    k = 2.0 * math.pi / (n - 1)
    return [a[0] - a[1] * math.cos(k * i) + a[2] * math.cos(2 * k * i)
            - a[3] * math.cos(3 * k * i) + a[4] * math.cos(4 * k * i) for i in range(n)]

def hann(n):
    k = 2.0 * math.pi / (n - 1)
    return [0.5 - 0.5 * math.cos(k * i) for i in range(n)]

def tables(win, f, rate, plain=False):
    # windowed cos/sin tables for one frequency; plain=True also keeps the
    # unwindowed ones, used to rebuild the sine wave and subtract it
    w = 2.0 * math.pi * f / rate
    cu = array("d", [math.cos(w * i) for i in range(len(win))])
    su = array("d", [math.sin(w * i) for i in range(len(win))])
    c = array("d", map(mul, win, cu))
    s = array("d", map(mul, win, su))
    return (c, s, sum(win)) + ((cu, su) if plain else ())

def fit(x, tab):
    # returns (amplitude, cos coefficient, sin coefficient) of that frequency in x
    c, s, wsum = tab[:3]
    a = 2.0 * sum(map(mul, x, c)) / wsum
    b = 2.0 * sum(map(mul, x, s)) / wsum
    return math.hypot(a, b), a, b

def amplitude(x, tab):
    return fit(x, tab)[0]

def subtract(x, tab, a, b):
    cu, su = tab[3], tab[4]
    return list(map(sub, x, map(add, map(mul, cu, repeat(a)), map(mul, su, repeat(b)))))

class Meter:
    def __init__(self, rate, tone, pl, window, tune_offset=0):
        self.tune_offset = tune_offset
        if rate % PEAK_BLOCK:
            raise SystemExit("--rate must be a multiple of %d" % PEAK_BLOCK)
        self.rate = rate
        self.k = hz_per_count(rate)
        self.tone = tone
        self.target = BESSEL_NULL * tone
        self.pl_mode = pl
        self.r1 = rate // PEAK_BLOCK
        self.d2 = max(1, round(self.r1 / PL_RATE))
        self.r2 = self.r1 / self.d2
        self.block = PEAK_BLOCK * self.d2
        step = int(rate / UPDATES_PER_S)
        self.step = step - step % self.block
        self.n1 = int(window * self.r1) // self.d2 * self.d2
        self.n2 = self.n1 // self.d2
        if self.tone >= self.r1 / 2:
            raise SystemExit("--tone must be below %.0f Hz at this --rate" % (self.r1 / 2))
        self.ft1 = flattop(self.n1)
        self.hn1 = hann(self.n1)
        self.search = max(tone * TONE_SEARCH_PCT / 100.0, TONE_SEARCH_MIN_HZ)
        self.lo_f = max(1.0, tone - self.search)
        self.hi_f = min(self.r1 / 2.0 - 1.0, tone + self.search)
        self.grid_step = 0.5 / window   # Hann main lobe is 4/window Hz wide
        # The search runs on the window mixed down by the nominal tone and averaged
        # in blocks of SEARCH_BLOCK samples (about 300 Hz), which keeps the whole
        # search range and costs little; amplitude is still measured on y.
        self.sb = max(1, round(self.r1 / 300.0))
        self.rs = self.r1 / self.sb
        ns = self.n1 // self.sb
        hs = hann(ns)
        w = 2.0 * math.pi * tone / self.r1
        hw = [hs[i // self.sb] for i in range(ns * self.sb)]
        self.mix_c = array("d", [hw[i] * math.cos(w * i) for i in range(len(hw))])
        self.mix_s = array("d", [hw[i] * math.sin(w * i) for i in range(len(hw))])
        self.ns = ns
        self.search_step = self.grid_step
        self.tone_f = None
        self.tone_tab = None
        self.set_tone(tone)
        self.pl_y = {}
        hn2 = hann(self.n2)
        if pl == "auto":
            cands = CTCSS
        elif pl == "off":
            cands = ()
        else:
            cands = (float(pl),)
        self.pl_tabs = [(f, tables(hn2, f, self.r2),
                         1.0 / (self.block * boxcar_gain(f, self.block, rate) * chain_gain(f, rate)))
                        for f in cands]
        self.y = array("d")
        self.z = array("d")
        self.total = 0

    def feed(self, x):
        # x: array('h') of discriminator counts, length a multiple of self.block
        b = PEAK_BLOCK
        y = x[0::b]
        for j in range(1, b):
            y = list(map(add, y, x[j::b]))
        y = array("d", y)
        z = y[0::self.d2]
        for j in range(1, self.d2):
            z = list(map(add, z, y[j::self.d2]))
        self.y.extend(y)
        self.z.extend(z)
        del self.y[:max(0, len(self.y) - self.n1)]
        del self.z[:max(0, len(self.z) - self.n2)]
        self.total += len(x)

    def ready(self):
        return len(self.y) >= self.n1

    def set_tone(self, f):
        self.tone_f = f
        self.tone_tab = tables(self.ft1, f, self.r1, plain=True)
        self.tone_corr = 1.0 / (PEAK_BLOCK * boxcar_gain(f, PEAK_BLOCK, self.rate)
                                * chain_gain(f, self.rate))

    def find_tone(self, r):
        # strongest Hann-windowed component between lo_f and hi_f, refined by
        # parabolic interpolation on the log amplitudes of the three grid points
        sb, ns = self.sb, self.ns
        n = ns * sb
        mr = list(map(mul, r[:n], self.mix_c))
        mi = list(map(mul, r[:n], self.mix_s))
        u = [sum(mr[j * sb:(j + 1) * sb]) for j in range(ns)]
        v = [sum(mi[j * sb:(j + 1) * sb]) for j in range(ns)]
        amps, fs = [], []
        f = self.lo_f
        while f <= self.hi_f + 1e-9:
            d = -2.0 * math.pi * (f - self.tone) / self.rs
            cd, sd = math.cos(d), math.sin(d)
            c = s_ = 0.0
            re, im = 1.0, 0.0
            for j in range(ns):
                c += u[j] * re + v[j] * im
                s_ += u[j] * im - v[j] * re
                re, im = re * cd - im * sd, re * sd + im * cd
            amps.append(math.hypot(c, s_))
            fs.append(f)
            f += self.search_step
        i = max(range(len(amps)), key=amps.__getitem__)
        f = fs[i]
        if 0 < i < len(amps) - 1 and min(amps[i - 1:i + 2]) > 0:
            la, lb, lc = (math.log(v) for v in amps[i - 1:i + 2])
            den = la - 2.0 * lb + lc
            if den < 0:
                f += max(-0.5, min(0.5, 0.5 * (la - lc) / den)) * self.grid_step
        return f, amps[i]

    def pl_table(self, f):
        # flat-top tables at the 12 kHz rate for the PL tone found (kept for reuse)
        if f not in self.pl_y:
            if len(self.pl_y) > 2:
                self.pl_y.clear()
            self.pl_y[f] = tables(self.ft1, f, self.r1, plain=True)
        return self.pl_y[f]

    def measure(self):
        # y: sums of PEAK_BLOCK discriminator counts at rate/PEAK_BLOCK; z: sums of
        # y at about PL_RATE, used only to find which CTCSS tone is present
        y, z, k = self.y, self.z, self.k
        n = len(y)
        mean = sum(y) / n
        ofs = mean / PEAK_BLOCK * k + self.tune_offset
        peak = max(max(y) - mean, mean - min(y)) / PEAK_BLOCK * k
        r = list(map(sub, y, repeat(mean)))
        found, _ = self.find_tone(r)
        if self.tone_f is None or abs(found - self.tone_f) > TONE_TRACK_HZ:
            self.set_tone(found)
        elif abs(found - self.tone_f) > 0.02:
            self.set_tone(self.tone_f + 0.5 * (found - self.tone_f))
        tone_c, ta, tb = fit(r, self.tone_tab)
        tone_hz = tone_c * self.tone_corr * k
        r = subtract(r, self.tone_tab, ta, tb)
        pl_f, pl_hz = None, 0.0
        if self.pl_tabs:
            best = None
            for f, htab, corr in self.pl_tabs:
                a = amplitude(z, htab) * corr * k
                if best is None or a > best[0]:
                    best = (a, f)
            if best[0] >= PL_DETECT_HZ or self.pl_mode != "auto":
                pl_f = best[1]
                tab = self.pl_table(pl_f)
                pl_c, pa, pb = fit(r, tab)
                pl_hz = pl_c * k / (PEAK_BLOCK * boxcar_gain(pl_f, PEAK_BLOCK, self.rate)
                                    * chain_gain(pl_f, self.rate))
                r = subtract(r, tab, pa, pb)
        resid_hz = math.sqrt(sum(map(mul, r, r)) / n) / PEAK_BLOCK * k
        snr = None
        if tone_hz >= MIN_TONE_HZ and resid_hz > 0:
            snr = 20.0 * math.log10(tone_hz / math.sqrt(2.0) / resid_hz)
        return dict(tone=tone_hz, tone_f=self.tone_f, pl_f=pl_f, pl=pl_hz, peak=peak, ofs=ofs,
                    resid=resid_hz, snr=snr)

    def line(self, m):
        if m["tone"] >= MIN_TONE_HZ:
            target = BESSEL_NULL * m["tone_f"]
            t = "tone %6.1fHz %6.4f kHz %+6.2f dB vs %.3f" % (
                m["tone_f"], m["tone"] / 1000.0, 20.0 * math.log10(m["tone"] / target),
                target / 1000.0)
        else:
            t = "tone %6.1fHz   --- (no tone)               " % self.tone
        if m["pl_f"] is not None:
            p = "PL %5.1fHz %5.3f kHz" % (m["pl_f"], m["pl"] / 1000.0)
        elif self.pl_mode == "off":
            p = "PL off              "
        else:
            p = "PL none             "
        s = "  S/N %4.1f dB" % m["snr"] if m["snr"] is not None else "  S/N  --   "
        w = ""
        if abs(m["ofs"]) > 3000.0:
            w = "  RETUNE: carrier %+.1f kHz off" % (m["ofs"] / 1000.0)
        return "%s | %s | pk %5.2f kHz | ofs %+5.2f kHz%s%s" % (
            t, p, m["peak"] / 1000.0, m["ofs"] / 1000.0, s, w)

def parse_freq(t):
    # "224.06M", "224060000", "446.325e6" -> Hz as an integer
    mult = {"k": 1e3, "K": 1e3, "m": 1e6, "M": 1e6, "g": 1e9, "G": 1e9}
    try:
        if t and t[-1] in mult:
            return int(round(float(t[:-1]) * mult[t[-1]]))
        return int(round(float(t)))
    except ValueError:
        raise SystemExit("cannot read frequency %r (use e.g. 224.06M)" % t)

def rtl_fm_cmd(a):
    tune = parse_freq(a.freq) + a.tune_offset
    cmd = ["rtl_fm", "-d", str(a.device if a.device is not None else 0), "-M", "fm",
           "-f", str(tune), "-s", str(a.rate), "-l", "0"]
    if a.gain is not None:
        cmd += ["-g", str(a.gain)]
    if a.ppm is not None:
        cmd += ["-p", str(a.ppm)]
    return cmd + ["-"]

def set_pdeathsig():
    # Linux: ask the kernel to send SIGTERM to rtl_fm if this script dies abruptly
    try:
        import ctypes
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, int(signal.SIGTERM), 0, 0, 0)
    except Exception:
        pass

def main():
    ap = argparse.ArgumentParser(description="Live FM deviation meter (reads rtl_fm output).")
    ap.add_argument("--device", type=int, help="RTL-SDR device index; starts rtl_fm itself")
    ap.add_argument("--freq", help="frequency for rtl_fm, e.g. 224.06M (needed with --device)")
    ap.add_argument("--gain", help="tuner gain in dB for rtl_fm (default: automatic)")
    ap.add_argument("--ppm", type=int, help="dongle frequency correction in ppm")
    ap.add_argument("--tune-offset", type=int, default=None,
                    help="Hz rtl_fm is tuned above --freq (default %d with --device and --print-cmd, 0 for piped input)" % TUNE_OFFSET_HZ)
    ap.add_argument("--rate", type=int, default=RATE, help="rtl_fm -s rate (default %(default)s)")
    ap.add_argument("--tone", type=float, default=TONE_HZ, help="test tone, Hz (default %(default)s)")
    ap.add_argument("--pl", default="auto", help="auto (default), off, or a PL frequency in Hz")
    ap.add_argument("--window", type=float, default=WINDOW_S, help="seconds (default %(default)s)")
    ap.add_argument("--log", action="store_true", help="scrolling lines with a time stamp")
    ap.add_argument("--print-cmd", action="store_true", help="print the rtl_fm command to pipe in, and exit")
    a = ap.parse_args()
    if a.pl not in ("auto", "off"):
        try:
            float(a.pl)
        except ValueError:
            ap.error("--pl must be auto, off, or a frequency in Hz")
    if a.tune_offset is None:
        a.tune_offset = TUNE_OFFSET_HZ if (a.device is not None or a.print_cmd) else 0
    if a.print_cmd:
        if not a.freq:
            ap.error("--print-cmd needs --freq")
        print(" ".join(rtl_fm_cmd(a)) + " | python3 " + os.path.basename(sys.argv[0])
              + " --tune-offset %d" % a.tune_offset
              + ("" if a.rate == RATE else " --rate %d" % a.rate))
        return 0
    meter = Meter(a.rate, a.tone, a.pl, a.window, a.tune_offset)
    child = None
    errf = None
    if a.device is not None:
        if not a.freq:
            ap.error("--device needs --freq")
        cmd = rtl_fm_cmd(a)
        sys.stderr.write("starting: %s\n" % " ".join(cmd))
        # rtl_fm's messages go to an unnamed temporary file (deleted automatically),
        # not a pipe: if this script were killed outright, rtl_fm writing to a dead
        # stderr pipe from its own signal handler loops on SIGPIPE instead of exiting
        errf = tempfile.TemporaryFile()
        try:
            child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf,
                                     preexec_fn=set_pdeathsig)
        except FileNotFoundError:
            raise SystemExit("rtl_fm not found; install the rtl-sdr package")
        src = child.stdout
    else:
        if sys.stdin.isatty():
            ap.error("nothing piped in; use --device N, or pipe rtl_fm in (see --print-cmd)")
        src = sys.stdin.buffer

    def on_term(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, on_term)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, on_term)

    nbytes = meter.step * 2
    skip = int(SKIP_START_S * a.rate) * 2   # bytes of startup audio to discard
    swap = sys.byteorder != "little"
    last = ""
    t0 = time.time()
    rc = 0
    try:
        sys.stderr.write("looking for the tone within %.1f-%.1f Hz; null target = 2.404826 x measured tone; "
                         "window %.1f s; skipping the first %.1f s...\n"
                         % (meter.lo_f, meter.hi_f, a.window, SKIP_START_S))
        while True:
            if skip > 0:
                d = src.read(skip)
                skip -= len(d)
                if len(d) == 0:
                    break
                continue
            data = src.read(nbytes)
            if not data or len(data) < nbytes:
                break
            x = array("h")
            x.frombytes(data)
            if swap:
                x.byteswap()
            meter.feed(x)
            if not meter.ready():
                continue
            last = meter.line(meter.measure())
            if a.log:
                print("%7.1f s  %s" % (time.time() - t0, last), flush=True)
            else:
                sys.stdout.write("\r" + last + "\033[K")
                sys.stdout.flush()
    except KeyboardInterrupt:
        pass
    finally:
        if child is not None:
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(3)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
            elif child.returncode not in (0, -signal.SIGTERM):
                rc = 1
                errf.seek(0)
                tail = errf.read().decode("ascii", "replace").splitlines()[-15:]
                sys.stderr.write("\nrtl_fm stopped (exit %s):\n%s\n" % (child.returncode, "\n".join(tail)))
        if not a.log and last:
            sys.stdout.write("\n")
        sys.stderr.write("read %.1f s of audio\n" % (meter.total / float(a.rate)))
    return rc

if __name__ == "__main__":
    sys.exit(main())
