#!/usr/bin/env python3
# make_diagrams.py - draws the four audio-chain block diagrams (letter landscape PDF + PNG).
# run (needs matplotlib): python3 diagrams/src/make_diagrams.py   -> writes the four -detailed PDFs into diagrams/
import textwrap, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
W, H = 11.0, 8.5
BOX_X, BOX_W, BOX_H = 0.35, 2.85, 0.44
TAG_X, CTL_X, TXT_X, RIGHT = 3.45, 4.25, 6.55, 10.75

def wrap(s, n): return textwrap.wrap(s, n, break_on_hyphens=False) or [""]

class L:  # layout parameters that change with font size
    pass

def setfs(fs):
    L.FS = fs; L.LH = fs / 72 * 1.25
    L.CTL_CH = int(33 * 7.6 / fs); L.TXT_CH = int(73 * 7.6 / fs)

def block_h(rows):
    h = 0
    for tag, ctl, txt in rows:
        h += max(len(wrap(ctl, L.CTL_CH)), len(wrap(txt, L.TXT_CH))) * L.LH + 0.04
    return h

def tag_box(ax, x, y, tag):
    styles = {"FIXED": ("white", "black"), "ADJUSTED": ("black", "white"), "TEST": ("white", "black")}
    fc, tc = styles[tag]
    ax.add_patch(Rectangle((x, y - L.LH * 0.85), 0.72, L.LH * 0.95, facecolor=fc, edgecolor="black",
                           linewidth=0.9, linestyle="-" if tag != "TEST" else (0, (2, 1.2))))
    ax.text(x + 0.36, y - L.LH * 0.38, tag, ha="center", va="center", fontsize=L.FS - 0.8,
            color=tc, fontweight="bold")

def layout(stages, conns, top, bottom):
    hs = [block_h(r) for r in conns]
    edge = BOX_H / 2 + 0.16
    seps = [max(hs[i] / 2 + hs[i + 1] / 2 + 0.12, BOX_H + 0.30) for i in range(len(conns) - 1)]
    total = edge + max(hs[0] / 2, 0) + sum(seps) + max(hs[-1] / 2, 0) + edge
    total = max(total, 2 * edge + sum(seps) + 0.0)
    return hs, seps, edge, (top - bottom) - (2 * edge + BOX_H + sum(seps) + 0.0)

def draw(fname, title, subtitle, stages, conns, notes):
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    ax.text(0.35, H - 0.35, title, fontsize=14, fontweight="bold", va="top")
    sub = wrap(subtitle, 165)
    for k, l in enumerate(sub):
        ax.text(0.35, H - 0.64 - k * 0.15, l, fontsize=8.3, va="top")
    yh = H - 0.70 - len(sub) * 0.15 - 0.08
    for fs in (7.6, 7.3, 7.0, 6.7, 6.4):
        setfs(fs)
        note_lines = []
        for n in notes: note_lines += [("- " if i == 0 else "  ") + l for i, l in enumerate(wrap(n, int(158 * 7.6 / fs)))]
        legend = ("Legend: boxes are audio stages; signal flows top to bottom. FIXED = set to a known value to match software levels/formats, then left alone. "
                  "ADJUSTED = set by measurement, per node. TEST = test file or program used at that point (not a setting). "
                  "The step file for each chain (MMDVM-TX-steps.txt, MMDVM-RX-steps.txt, USB-TX-steps.txt, USB-RX-steps.txt) has the full procedure.")
        leg_lines = wrap(legend, int(175 * 7.6 / fs))
        bottom = 0.25 + (len(note_lines) + len(leg_lines) + 1.3) * L.LH + 0.15
        top = yh - 0.25
        hs = [block_h(r) for r in conns]
        # gap centres: first gap at least box+arrow below top, then spaced so blocks never overlap
        g = [top - (BOX_H + 0.14)]
        g[0] = min(g[0], top - hs[0] / 2)
        for i in range(1, len(conns)):
            g.append(g[-1] - max(hs[i - 1] / 2 + hs[i] / 2 + 0.10, BOX_H + 0.26))
        last_box_bottom = g[-1] - max(hs[-1] / 2, BOX_H / 2 + 0.17) - BOX_H / 2 - 0.0
        if g[-1] - (BOX_H + 0.14) >= bottom and g[-1] - hs[-1] / 2 >= bottom:
            break
    slack = (g[-1] - max(BOX_H + 0.14, hs[-1] / 2)) - bottom
    if slack > 0 and len(conns) > 1:
        add = min(slack * 0.9 / (len(conns) - 1), 0.6)
        g = [gi - i * add for i, gi in enumerate(g)]
    # box centres
    cs = [g[0] + BOX_H / 2 + 0.13]
    for i in range(1, len(conns)):
        cs.append((g[i - 1] + g[i]) / 2)
    cs.append(g[-1] - BOX_H / 2 - 0.13)
    # header
    ax.text(TAG_X, yh, "Type", fontsize=L.FS, fontweight="bold", va="top")
    ax.text(CTL_X, yh, "Control (where it is set)", fontsize=L.FS, fontweight="bold", va="top")
    ax.text(TXT_X, yh, "How it is set: procedure (step file), test file / program", fontsize=L.FS, fontweight="bold", va="top")
    ax.plot([TAG_X, RIGHT], [yh - 0.16, yh - 0.16], color="black", lw=0.6)
    for (name, sub2), cy in zip(stages, cs):
        ax.add_patch(Rectangle((BOX_X, cy - BOX_H / 2), BOX_W, BOX_H, facecolor="white", edgecolor="black", lw=1.4))
        ax.text(BOX_X + 0.08, cy + 0.10, name, fontsize=8.4, fontweight="bold", va="center")
        for k, l in enumerate(wrap(sub2, 50)[:2]):
            ax.text(BOX_X + 0.08, cy - 0.055 - k * 0.11, l, fontsize=6.6, va="center")
    ax_x = BOX_X + BOX_W / 2
    for i, rows in enumerate(conns):
        y1 = cs[i] - BOX_H / 2; y2 = cs[i + 1] + BOX_H / 2
        ax.add_patch(FancyArrowPatch((ax_x, y1), (ax_x, y2), arrowstyle="-|>", mutation_scale=12, lw=1.4, color="black", shrinkA=0, shrinkB=0))
        gy = g[i]; bh = hs[i]
        ax.plot([ax_x, TAG_X - 0.10], [gy, gy], color="black", lw=0.6)
        ax.plot([TAG_X - 0.10, TAG_X - 0.10], [gy - bh / 2 + 0.03, gy + bh / 2 - 0.01], color="black", lw=1.0)
        ty = gy + bh / 2
        for tag, ctl, txt in rows:
            cl, tl = wrap(ctl, L.CTL_CH), wrap(txt, L.TXT_CH)
            n = max(len(cl), len(tl))
            tag_box(ax, TAG_X, ty, tag)
            for k, l in enumerate(cl):
                ax.text(CTL_X, ty - k * L.LH, l, fontsize=L.FS, fontweight="bold", va="top")
            for k, l in enumerate(tl):
                ax.text(TXT_X, ty - k * L.LH, l, fontsize=L.FS, va="top")
            ty -= n * L.LH + 0.04
    yy = bottom - 0.10
    ax.plot([0.35, RIGHT], [yy + 0.06, yy + 0.06], color="black", lw=0.6)
    ax.text(0.35, yy, "Notes", fontsize=L.FS, fontweight="bold", va="top"); yy -= L.LH
    for l in note_lines:
        ax.text(0.35, yy, l, fontsize=L.FS, va="top"); yy -= L.LH
    yy -= L.LH * 0.3
    for l in leg_lines:
        ax.text(0.35, yy, l, fontsize=L.FS - 0.2, va="top", style="italic"); yy -= L.LH
    pdf = os.path.join(OUT, fname + "-detailed.pdf")
    fig.savefig(pdf); fig.savefig(os.path.join(OUT, fname + "-detailed.png"), dpi=110)
    plt.close(fig)
    print("wrote", pdf, "font", L.FS, "fits", cs[-1] - BOX_H / 2 >= bottom - 0.01)

F, A, T = "FIXED", "ADJUSTED", "TEST"
SRC = "Source: the chosen tone source (TONE-SOURCE.txt); its deviation D is read with the meter"

# ---------------- MMDVM RX ----------------
draw("mmdvm-rx-chain", "MMDVM-equipped node: receive chain (RF to HamVOIP)",
     "446.325 (node 403983), 145.13 (597860), 147.42 (403984), 444.0 (597862); all narrow, target 2.5 kHz. Firmware 1a3b2ec on all; MMDVMHost 05b10ac (145.13: 45e651c, same FM code). Reference: 9600 peak = target deviation.",
     [("Radio receiver", "discriminator audio, flat"),
      ("MMDVM board, RX side", "RX pot, 12-bit ADC (+/-2048), CLIP LED"),
      ("MMDVM firmware, FM", "RXLevel scale/unscale, blanking, COS or CTCSS gate, bandpass, /3 to 8 kHz, 12-bit clamp"),
      ("MMDVMHost [FM] RX (FMControl)", "/2048 x RXAudioGain, de-emphasis, 300-2700 Hz bandpass"),
      ("MMDVMHost [FM Network] USRP out", "float x 32767 to int16, no clamp (wraps)"),
      ("HamVOIP chan_usrp", "USRP/<MMDVMHost IP>:<LocalPort>:<GatewayPort>"),
      ("app_rpt node", "conference: links, local TX"),
      ("Linked nodes", "other nodes' transmitters")],
     [[(A, "Board RX pot (hardware, on site)", "Only if the CLIP LED lights or the level is out of reach of RXAudioGain (MMDVM-RX-steps.txt). " + SRC + "; on 147.42 / 444.0 it must carry CTCSS 97.4 / 141.3 Hz."),
       (F, "Radio discriminator level and wiring", "Radio programming, not touched. Wiring (flat vs de-emphasized) is what the two-tone RX check tests (see DeEmphasis below).")],
      [(F, "RXLevel  [Modem]", "Unchanged (belongs to the digital modes). FM multiplies by it and divides by it again, so it cancels."),
       (F, "MaxDevLevel=0  [FM]", "REQUIRED before receive work (MMDVM-RX-steps.txt R1): blanking off. Any other value replaces loud samples with a 2 kHz bleep, also toward HamVOIP."),
       (F, "AccessMode  [FM]", "Unchanged. 0 = COS (446.325, 145.13). 1 = CTCSS only (147.42 97.4 Hz, 444.0 141.3 Hz): RX test signals need the tone.")],
      [(F, "Firmware constants, serial link", "Anti-alias 300-2700 Hz bandpass, /3 downsample, 12-bit clamp; packed 12-bit samples to the Pi. Nothing to set.")],
      [(A, "RXAudioGain  [FM Network]", "Start 1.0; T = 9600 x D / 2.5 x tone factor, new = old x T / R, R = tone-amp read with tools/usrp_pcap_level.py --tone <Hz> (MMDVM-RX-steps.txt). " + SRC + "."),
       (F, "DeEmphasis=1  [FM Network]", "Set as the baseline value (all four nodes are 1), then optionally confirmed by the two-tone RX check (MMDVM-RX-steps.txt): tools/two_tone_read.py rx-dev mmdvm, from the two tones' peaks and the source's measured deviations."),
       (F, "300-2700 Hz bandpass", "MMDVMHost constant (removes CTCSS). Nothing to set.")],
      [(F, "USRP format and ports", "int16 little-endian, 8 kHz, 160 samples per packet; [FM Network] LocalPort / GatewayPort unchanged."),
       (T, "tools/usrp_pcap_level.py", "Passive tcpdump capture of this link; prints peak and the level of the --tone you give it, per second (receive level and two-tone check, MMDVM-RX-steps.txt).")],
      [(F, "chan_usrp", "Copies audio, no gain. Nothing to set.")],
      [(F, "Node-to-node link gain", "Unity; nothing to set in HamVOIP.")]],
     ["446.325 only (repeater mode): local repeat stays inside the firmware: ADC, x RFAudioBoost (whole number, chosen so the meter reads repeated deviation = received deviation; MMDVM-RX-steps.txt), bandpass, + CTCSS, x FMTXLevel, DAC. It never passes through HamVOIP.",
      "145.13 and 444.0: the radio repeats internally, outside this chain. 147.42 is simplex.",
      "app_rpt duplex 0 (403983, 403984) and 1 (597860, 597862): while a node's own receiver is active, no network audio goes to its transmitter (receiver priority).",
      "145.13 only: users heard by remote receivers 1301 / 1302 (narrow) arrive at node 597860 by monitor link (USB receive chain). Drop the monitor links to 1301 / 1302 while testing the main receiver (MMDVM-RX-steps.txt); test 1301 and 1302 one at a time (USB-RX-steps.txt)."])

# ---------------- MMDVM TX ----------------
draw("mmdvm-tx-chain", "MMDVM-equipped node: transmit chain (HamVOIP to RF)",
     "446.325 (node 403983), 145.13 (597860, tuned last), 147.42 (403984), 444.0 (597862); all narrow, target 2.5 kHz. Reference: 9600 peak = target deviation; the carrier null is 2.414 kHz for 1004 Hz.",
     [("app_rpt node", "network / link audio; test tones injected here"),
      ("HamVOIP chan_usrp", "sends only while the node's TX is keyed"),
      ("MMDVMHost [FM Network] USRP in", "int16 / 65536 to float"),
      ("MMDVMHost [FM] TX (FMControl)", "x TXAudioGain, pre-emphasis, 12-bit pack, no clamp (wraps)"),
      ("MMDVM firmware, FM", "x3 upsample, x ExtAudioBoost, bandpass, + CTCSS, x FMTXLevel"),
      ("MMDVM board, TX side", "12-bit DAC (clean clamp), TX pot"),
      ("Radio transmitter", "flat modulator input"),
      ("On air", "meter / SDR read the deviation")],
     [[(T, "Tone injection", "TXAudioGain trim: tools/hamvoip_step_tones.sh plays the stepped tones tones/steps-narrow/ (wide node: tones/steps-wide/); confirm with tones/ref-narrow-1004Hz-9271.sln (wide node: tones/ref-wide-1004Hz-5795.sln), then tones/ref-level-1004Hz-9600.sln. Two-tone check: tones/two-tone-504Hz-1600.sln and tones/two-tone-2016Hz-1600.sln. 145.13 / 444.0 (duplex 1): rpt localplay <node> <file>. 446.325 / 147.42 (duplex 0): drop the node's links (rpt fun <node> *76), rpt playback <node> <file>, relink. See MMDVM-TX-steps.txt."),
       (F, "Link gain", "Unity; nothing to set.")],
      [(F, "chan_usrp, USRP ports", "Copies audio, no gain. Ports unchanged.")],
      [(A, "TXAudioGain  [FM Network]", "Starting value from mmdvm-tx-tables.pdf table 2 (from ExtAudioBoost and wide/narrow). Then trim with the stepped tones from tools/hamvoip_step_tones.sh until the meter reads 2.414 kHz (SDR: carrier null), confirm with the single reference tone, then the 9600 file reads 2.500 kHz (MMDVM-TX-steps.txt)."),
       (F, "PreEmphasis=1  [FM Network]", "Set as the baseline value, then confirmed by the two-tone TX check (MMDVM-TX-steps.txt): the meter at 504 Hz and 2016 Hz, tools/two_tone_read.py tx-dev mmdvm (expect +12.3 dB).")],
      [(F, "12-bit packed samples (serial)", "Wraps above full scale; ExtAudioBoost keeps the clean DAC clip below it."),
       (A, "ExtAudioBoost  [FM]", "Picked from the FMTXLevel result (mmdvm-tx-tables.pdf table 1: 2 to 5).")],
      [(A, "FMTXLevel  [Modem]", "MMDVMCal FM mode (MMDVM-TX-steps.txt), '12.5Khz 2.50Khz' step (1043.5 Hz; wide node: '20Khz 4.0Khz' step, plays 1600 Hz); raise until the SDR Bessel carrier null (the meter reads 0.00 dB). Written as an explicit line after TXLevel."),
       (A, "CTCSSLevel  [FM]", "0 while tuning, exactly one line. Then 7 (about 0.38 kHz narrow), checked on the meter's PL column with the 9600 file (MMDVM-TX-steps.txt step 13)."),
       (F, "TXLevel [Modem], CW ID / ack levels [FM]", "Unchanged (digital modes; CW ID and ack only act on 446.325).")],
      [(F, "Board TX pot (hardware)", "Left as set for DMR. On site only if the FMTXLevel result is below 20.2 % (mmdvm-tx-tables.pdf table 1).")],
      [(F, "Radio deviation settings", "Radio programming, not touched (flat input). The two-tone TX check shows if the radio adds its own pre-emphasis."),
       (T, "Meter and SDR", "Bessel carrier null (FMTXLevel), meter readings of the reference tones (TXAudioGain), the two tones and the PL level (MMDVM-TX-steps.txt).")]],
     ["446.325 (repeater mode): local repeat audio joins inside the firmware (x RFAudioBoost), then shares the bandpass, CTCSS and FMTXLevel stages.",
      "145.13 and 444.0: the radio repeats internally; its repeat deviation is set in the radio, outside this chain. 145.13 fallback: radio repeat off by DTMF, HamVOIP repeat.",
      "Receiver priority: on duplex 0/1 nodes nothing reaches this chain while that node's own receiver is active.",
      "145.13: users heard only by remote receivers 1301 / 1302 are transmitted through this chain."])

# ---------------- USB RX ----------------
draw("usb-rx-chain", "USB audio interface node: receive chain (RF to HamVOIP)",
     "146.97 (597861), 224.06 (403981), 53.07 RX (1102): wide 4.0 kHz. 145.13 remote receivers 1301 and 1302: narrow 2.5 kHz. chan_simpleusb (chan_usbradio is noload). Receive result = the node's transmit factor.",
     [("Radio receiver", "discriminator (flat) or speaker / accessory audio"),
      ("USB sound fob (CM1xx)", "mic input, Mic Boost, capture volume, ADC 48 kHz"),
      ("chan_simpleusb RX DSP", "FIR /6 to 8 kHz, deemphasis, plfilter, x rxvoiceadj"),
      ("app_rpt node", "conference: links, local TX"),
      ("Linked nodes / own TX", "duplex=2 nodes repeat here at unity")],
     [[(F, "Radio output level; COS / CTCSS lines", "Radio programming and wiring, not touched. carrierfrom / ctcssfrom unchanged; where CTCSS is decoded (e.g. 1301) the source must carry the tone."),
       (F, "rxboost  (Mic Boost, about 20 dB)", "Unchanged (hardware match)."),
       (A, "rxmixerset  (ALSA Mic Capture Volume)", "In simpleusb-tune-menu (USB-RX-steps.txt). " + SRC + ". Repeat nodes: set until output deviation / input deviation = the node's transmit factor (146.97 0.86, 224.06 0.99). 1301 / 1302: until the tone into MMDVMHost reads 9600 x D / 2.5. Its fraction becomes rxvoiceadj (x1.0 to 1.188).")],
      [(F, "Decimating FIR", "48 to 8 kHz. Constant.")],
      [(F, "deemphasis  [usbX] simpleusb.conf", "Set per wiring and left alone (146.97 yes, 224.06 / 1102 no, 1301 / 1302 not set = no). Optional check (USB-RX-steps.txt): the input-to-output ratio at 504 Hz and at 2016 Hz must agree within 10 %."),
       (F, "plfilter", "Unchanged (300 Hz high-pass)."),
       (T, "Deviation meter, tools/usrp_pcap_level.py", "Meter on the source (input frequency) and on the node's output; 1301 / 1302 are read with tcpdump on the Norwich Pi (USB-RX-steps.txt). DTMF cannot be the source: it is muted here (TONE-SOURCE.txt).")],
      [(F, "Link gain; HamVOIP repeat (duplex=2)", "Unity; nothing to set. Local repeat on 146.97, 224.06 and 53.07 follows from the RX (USB-RX-steps.txt) and TX (USB-TX-steps.txt) calibration.")]],
     ["53.07: received on 1102 (6m RX Pi), monitor-linked into 403982 (hub), which transmits on usb1002.",
      "1301 (Hartford Pi) and 1302 (6m RX Pi): 145.13's remote receivers, receive only. Monitor-linked into 597860, which sends them out 145.13 through the MMDVM transmit chain.",
      "chan_simpleusb has no limiter. Changing deemphasis moves the 1004 Hz level by about 1 dB, which is why the emphasis check comes before the level setting. The simpleusb-tune-menu RX display (75 columns) is only a rough live check now."])

# ---------------- USB TX ----------------
draw("usb-tx-chain", "USB audio interface node: transmit chain (HamVOIP to RF)",
     "146.97 (597861), 224.06 (403981), 53.07 TX (403982); all duplex=2, wide, target 4.0 kHz. Reference: 9600 peak = target deviation; the reference file reads 2.414 kHz on the meter.",
     [("app_rpt node", "link audio and own RX (duplex=2 repeat); test tones here"),
      ("chan_simpleusb TX DSP", "x1.09375, x txdsplvl/999, preemphasis, 6x hold + FIR to 48 kHz"),
      ("USB sound fob (CM1xx)", "DAC, Speaker volume: left txmixaset, right txmixbset"),
      ("Radio transmitter", "TX audio input (flat or mic path); radio adds CTCSS"),
      ("On air", "meter / SDR read the deviation")],
     [[(T, "Tone injection", "rpt localplay <node> <file> with tones/ref-wide-1004Hz-5795.sln (meter reads 2.414 kHz), then tones/ref-level-1004Hz-9600.sln (4.000 kHz); two-tone check: tones/two-tone-504Hz-1600.sln and tones/two-tone-2016Hz-1600.sln. See USB-TX-steps.txt."),
       (F, "Link / repeat gain", "Unity; nothing to set.")],
      [(A, "txdsplvl  [tune file]", "Trimmed down from 999 until the reference file reads 2.414 kHz (USB-TX-steps.txt): new = old x 2.414 / reading. Now 146.97 999, 224.06 730, 53.07 TX 968."),
       (F, "preemphasis  [usbX] simpleusb.conf", "Set per wiring by the two-tone TX check (USB-TX-steps.txt): the meter at 504 Hz and 2016 Hz, tools/two_tone_read.py tx-dev usb-pre-yes or usb-pre-no. Then left alone (146.97 yes)."),
       (F, "x1.09375, upsampling FIR, tx_audio_level_method", "Constants / unchanged.")],
      [(A, "txmixaset or txmixbset (the output wired to the radio)", "In simpleusb-tune-menu, until the meter reads a little above 2.414 kHz with tones/ref-wide-1004Hz-5795.sln (USB-TX-steps.txt). Now 146.97 999, 224.06 8, 53.07 TX 256.")],
      [(F, "Radio deviation, limiter, CTCSS", "Radio programming. CTCSS can't be switched off remotely; the meter reads the tone through it. CTCSS level is a radio setting, not set in USB-TX-steps.txt."),
       (T, "Deviation meter", "tools/test_deviation_meter.py: reference tones and the two tones (USB-TX-steps.txt).")]],
     ["HamVOIP does the local repeat on these nodes (duplex=2): the node's own receive audio enters at app_rpt at unity.",
      "chan_simpleusb has no limiter (only clamps at +/-32765 and +/-32767). The radio's own limiter acts only if the fob feeds its mic path.",
      "224.06: txmixaset is 8, at the bottom of the log curve (about 1.9 dB per step), so txdsplvl (730) does the fine trim. 146.97 is out of gain range at 999 / 999 (the 9600 file reads 3.43 kHz, 0.857 x the target)."])
