#!/usr/bin/env python3
# two_tone_read.py - turns two-tone emphasis-check readings into a verdict.
#
# TX check (read on the SDR spectrum while the node transmits tones/two-tone-*.sln):
#   python3 two_tone_read.py tx <chain> <504 carrier dB> <504 sideband dB> <2016 carrier dB> <2016 sideband dB>
#     carrier dB  = height of the carrier line; sideband dB = height of ONE first sideband
#                   (504 Hz or 2016 Hz away from the carrier). Any dB scale, same for all four.
#     <chain> = mmdvm | usb-pre-yes | usb-pre-no   (the node's current software emphasis)
# TX check from the deviation meter (tools/test_deviation_meter.py), no SDR dB reading needed:
#   python3 two_tone_read.py tx-dev <chain> <504 Hz deviation kHz> <2016 Hz deviation kHz>
#     run the meter once with --tone 504 and once with --tone 2016 while tones/two-tone-alt-504-2016-1600.sln plays;
#     <chain> is the same as for tx. The verdict is the same as the SDR route (it uses the 2016-vs-504 deviation ratio).
# RX check (read in HamVOIP while the receiver hears a pre-emphasized source sending the tones):
#   python3 two_tone_read.py rx <chain> <504 peak> <2016 peak>
#     peaks = linear int16 peaks (usrp_pcap_level.py, or the simpleusb-tune-menu RX display)
#     <chain> = mmdvm | usb-de-yes | usb-de-no
# RX check normalised by the source's own deviation (tones from any source, flat or pre-emphasized, read with the deviation meter):
#   python3 two_tone_read.py rx-dev <chain> <504 peak> <2016 peak> <504 deviation kHz> <2016 deviation kHz>
#     deviations = the meter's reading on the source at each tone; peaks as for rx. The tool divides each peak by its
#     deviation and adds 11.4 dB (the rise of an ideal 750 us pre-emphasized source) to match the expected values below.
# Expected values come from two_tone_calc.py (source coefficients). Only Python 3 standard library.
import math, sys

def J(n, x):                     # Bessel J0/J1 by power series (exact enough for x < 4)
    s, k, term = 0.0, 0, (x/2)**n / math.factorial(n)
    while True:
        s += term; k += 1
        term *= -(x*x/4) / (k*(k+n))
        if abs(term) < 1e-15: return s

def beta_from_ratio_db(r_db):    # invert J1/J0 on 0 < beta < 2.405 (first carrier null)
    lo, hi = 1e-6, 2.4048
    for _ in range(200):
        mid = (lo+hi)/2
        if 20*math.log10(J(1, mid)/J(0, mid)) < r_db: lo = mid
        else: hi = mid
    return (lo+hi)/2

# 2016-vs-504 Hz level difference (dB) for each wiring case, from two_tone_calc.py
CASES = {
 'tx': {
  'mmdvm':       [(12.30, 'radio input flat: PreEmphasis=1 is RIGHT'),
                  (23.68, 'radio adds its own pre-emphasis (double): set PreEmphasis=0'),
                  (0.05,  'no pre-emphasis anywhere: PreEmphasis is not active (check the ini line)')],
  'usb-pre-yes': [(10.73, 'radio input flat: preemphasis=yes is RIGHT'),
                  (22.11, 'radio mic path adds pre-emphasis (double): set preemphasis=no')],
  'usb-pre-no':  [(-0.44, 'radio input flat, nothing pre-emphasizes: set preemphasis=yes'),
                  (10.94, 'radio mic path pre-emphasizes: preemphasis=no is RIGHT')]},
 'rx': {
  'mmdvm':       [(-1.96, 'discriminator flat: DeEmphasis=1 is RIGHT'),
                  (-13.35,'radio output already de-emphasized (double): set DeEmphasis=0'),
                  (11.43, 'no de-emphasis anywhere: DeEmphasis is not active (check the ini line)')],
  'usb-de-yes':  [(1.85,  'discriminator flat: deemphasis=yes is RIGHT'),
                  (-9.53, 'radio output already de-emphasized (double): set deemphasis=no')],
  'usb-de-no':   [(12.0,  'discriminator flat, nothing de-emphasizes: set deemphasis=yes'),
                  (0.6,   'radio output already de-emphasized: deemphasis=no is RIGHT')]}}

RX_SOURCE_RISE_DB = 11.4   # 2016-vs-504 Hz deviation rise of an ideal 750 us pre-emphasized source at equal audio level

def verdict(kind, chain, d):
    cases = CASES[kind][chain]
    best = min(cases, key=lambda c: abs(c[0]-d))
    print("measured 2016-vs-504 Hz difference: %+.1f dB" % d)
    for v, t in cases: print("   expected %+6.1f dB  %s" % (v, t))
    print("nearest: %s  (off by %+.1f dB)" % (best[1], d-best[0]))
    if abs(d-best[0]) > 4: print("WARNING: more than 4 dB from every case - repeat the reading before changing anything")

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 6 and a[0] == 'tx':
        c5, s5, c20, s20 = map(float, a[2:])
        b5, b20 = beta_from_ratio_db(s5-c5), beta_from_ratio_db(s20-c20)
        d5, d20 = b5*504/1000, b20*2016/1000
        print("504 Hz : sideband %+.1f dB re carrier -> index %.3f -> deviation %.3f kHz" % (s5-c5, b5, d5))
        print("2016 Hz: sideband %+.1f dB re carrier -> index %.3f -> deviation %.3f kHz" % (s20-c20, b20, d20))
        if b5 > 2.3 or b20 > 2.3: print("WARNING: index near the first carrier null; use a quieter tone file")
        verdict('tx', a[1], 20*math.log10(d20/d5))
    elif len(a) == 4 and a[0] == 'tx-dev':
        d5, d20 = float(a[2]), float(a[3])
        print("504 Hz : deviation %.3f kHz\n2016 Hz: deviation %.3f kHz" % (d5, d20))
        verdict('tx', a[1], 20*math.log10(d20/d5))
    elif len(a) == 6 and a[0] == 'rx-dev':
        p5, p20, d5, d20 = map(float, a[2:])
        norm = 20*math.log10((p20/d20)/(p5/d5))
        print("peak per kHz of source deviation: 504 Hz %.0f, 2016 Hz %.0f  (2016-vs-504 %+.1f dB; +11.4 dB added below to match the table)" % (p5/d5, p20/d20, norm))
        verdict('rx', a[1], norm + RX_SOURCE_RISE_DB)
    elif len(a) == 4 and a[0] == 'rx':
        p5, p20 = float(a[2]), float(a[3])
        verdict('rx', a[1], 20*math.log10(p20/p5))
    else:
        print(__doc__ if __doc__ else open(__file__).read().split('import')[0]); sys.exit(1)
