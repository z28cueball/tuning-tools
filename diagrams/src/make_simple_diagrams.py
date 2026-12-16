#!/usr/bin/env python3
# make_simple_diagrams.py - simple overview diagrams: audio path + user-adjustable settings.
# run (needs matplotlib): python3 diagrams/src/make_simple_diagrams.py   -> writes the four simple PDFs into diagrams/
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
W, H = 11.0, 8.5
MONO = "DejaVu Sans Mono"
S, T = "SET", "TUNED"
TW, TH = 0.74, 0.30   # tag size

def tag(ax, x, yc, t):
    if t == "TUNED":
        ax.add_patch(Rectangle((x, yc - TH / 2), TW, TH, facecolor="black", edgecolor="black", lw=1))
        col = "white"
    else:
        ax.add_patch(Rectangle((x, yc - TH / 2), TW, TH, facecolor="white", edgecolor="black", lw=1))
        col = "black"
    ax.text(x + TW / 2, yc, t, ha="center", va="center", fontsize=10.5, fontweight="bold", color=col)

def draw(fname, title, subtitle, boxes, footnotes):
    """boxes: (name, sub_lines, plain_text_lines, [(tag, key, notes)])"""
    n = len(boxes)
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis("off")
    ax.text(W / 2, H - 0.38, title, fontsize=19, fontweight="bold", ha="center", va="top")
    ax.text(W / 2, H - 0.80, subtitle, fontsize=12, ha="center", va="top", color="0.25")

    margin = 0.35
    gap = 0.32
    bw = (W - 2 * margin - (n - 1) * gap) / n
    top, bh = H - 1.25, 1.25
    xs = [margin + i * (bw + gap) for i in range(n)]
    for i, (name, sub, plain, items) in enumerate(boxes):
        x = xs[i]
        ax.add_patch(Rectangle((x, top - bh), bw, bh, facecolor="0.93", edgecolor="black", lw=1.6))
        nl = len(name) + len(sub)
        y0 = top - bh / 2 + (nl - 1) * 0.125
        for k, l in enumerate(name):
            ax.text(x + bw / 2, y0 - k * 0.30, l, ha="center", va="center", fontsize=11.5, fontweight="bold")
        for k, l in enumerate(sub):
            ax.text(x + bw / 2, y0 - (len(name) + k) * 0.25 - 0.02, l, ha="center", va="center", fontsize=11, color="0.15")
        if i < n - 1:
            ax.add_patch(FancyArrowPatch((x + bw + 0.05, top - bh / 2), (x + bw + gap - 0.05, top - bh / 2),
                                         arrowstyle="-|>", mutation_scale=20, lw=2.0, color="black"))
        # content under the box, centered in the column
        y = top - bh - 0.35
        for l in plain:
            ax.text(x + bw / 2, y, l, ha="center", va="top", fontsize=11.5, family=MONO)
            y -= 0.28
        for t, key, notes in items:
            if n >= 5:
                # tag above key (narrow columns)
                tag(ax, x + (bw - TW) / 2, y - 0.14, t)
                y -= 0.34
                ax.text(x + bw / 2, y, key, ha="center", va="top", fontsize=11.5, family=MONO, fontweight="bold")
                y -= 0.30
            else:
                kw = len(key) * 0.096
                total = TW + 0.10 + kw
                xx = x + (bw - total) / 2
                tag(ax, xx, y - 0.12, t)
                ax.text(xx + TW + 0.10, y - 0.12, key, ha="left", va="center", fontsize=11.5, family=MONO, fontweight="bold")
                y -= 0.36
            for nl2 in notes:
                ax.text(x + bw / 2, y, nl2, ha="center", va="top", fontsize=11, color="0.15")
                y -= 0.25
            y -= (0.14 if n >= 5 else 0.26)

    # bottom: footnotes then legend
    base = 0.40
    ly = base
    x = margin
    ax.text(x, ly, "Legend:", fontsize=11.5, fontweight="bold", va="center"); x += 0.95
    tag(ax, x, ly, "SET"); x += TW + 0.12
    ax.text(x, ly, "value given by the analysis, entered as shown", fontsize=11.5, va="center"); x += 4.55
    tag(ax, x, ly, "TUNED"); x += TW + 0.12
    ax.text(x, ly, "adjusted per node by measurement", fontsize=11.5, va="center")
    if len(footnotes) == 2:
        ax.text(margin, ly + 0.63, footnotes[0], fontsize=11, va="center", color="0.15")
        ax.text(margin, ly + 0.36, footnotes[1], fontsize=11, va="center", color="0.15")
    else:
        fy = ly + 0.36 + (len(footnotes) - 1) * 0.27
        for l in footnotes:
            ax.text(margin, fy, l, fontsize=11, va="center", color="0.15"); fy -= 0.27

    pdf = os.path.join(OUT, fname + ".pdf")
    fig.savefig(pdf); fig.savefig(os.path.join(OUT, fname + ".png"), dpi=110)
    plt.close(fig)
    print("wrote", pdf, "box width %.2f in" % bw)

RADIO_RX = (["Radio"], ["receiver", "discriminator"], ["radio programming,", "not touched"], [])
RADIO_TX = (["Radio"], ["transmitter", "modulator"], ["radio programming,", "not touched"], [])
HAM = (["HamVOIP"], ["app_rpt node", "rpt.conf"], ["no level settings for", "node-to-node links", "(unity)"], [])

draw("mmdvm-rx-chain", "MMDVM node: receive audio path (radio to HamVOIP)",
     "Tuned with quick-ref/3-MMDVM-RX.txt. Narrow 2.5 kHz or wide 4.0 kHz, per the radio.",
     [RADIO_RX,
      (["MMDVM board"], ["RX pots (hardware)"], [],
       [(S, "Coarse RX level", ["unchanged (on site only)"]),
        (S, "Fine-tune RX level", ["unchanged (on site only)"])]),
      (["MMDVMHost (RF)"], ["MMDVM.ini", "[FM]"], [],
       [(S, "MaxDevLevel=0", ["(required: RX blanking off)"]),
        (S, "CTCSSLevel=", ["exactly one line"])]),
      (["MMDVMHost", "(FM Network)"], ["MMDVM.ini", "[FM Network]"], [],
       [(S, "DeEmphasis=1", ["(sets K: TABLES.txt)"]),
        (T, "RXAudioGain=", ["until test-node tone-amp", "= HT deviation x K"])]),
      HAM],
     ["Firmware local repeat (LinkMode=0) uses RFAudioBoost: quick-ref/6-MMDVM-LOCAL-REPEAT.txt."])

draw("mmdvm-tx-chain", "MMDVM node: transmit audio path (HamVOIP to radio)",
     "Tuned with quick-ref/1-MMDVM-TX.txt. Narrow 2.5 kHz or wide 4.0 kHz, per the radio.",
     [HAM,
      (["MMDVMHost", "(FM Network)"], ["MMDVM.ini", "[FM Network]"], [],
       [(T, "TXAudioGain=", ["start from table 2,", "trim to 2.414 kHz"]),
        (S, "PreEmphasis=1", ["(confirmed by", "two-tone check)"])]),
      (["MMDVMHost (RF)"], ["MMDVM.ini", "[Modem], [FM]"], [],
       [(S, "TXLevel=", ["not changed (digital)"]),
        (T, "FMTXLevel=", ["MMDVMCal Bessel null"]),
        (S, "ExtAudioBoost=2..5", ["(table 1, from FMTXLevel)"]),
        (T, "CTCSSLevel= *", ["0 while tuning, then set"])]),
      (["MMDVM board"], ["TX pot (hardware)"], [],
       [(S, "Fine-tune TX level", ["unchanged (on site only)"])]),
      RADIO_TX],
     ["* One CTCSSLevel line only; MMDVMHost uses the last one it reads.",
      "Firmware local repeat (LinkMode=0) joins before FMTXLevel, scaled by RFAudioBoost (whole numbers)."])

draw("usb-rx-chain", "USB node: receive audio path (radio to HamVOIP)",
     "Tuned with quick-ref/4-USB-RX.txt (test node) or quick-ref/5-RX-RATIO.txt (input/output ratio).",
     [RADIO_RX,
      (["HamVOIP simpleusb"], ["simpleusb.conf and", "simpleusb_tune_*.conf"], [],
       [(T, "rxboost= *", ["0 if too hot at low rxmixerset", "(simpleusb.conf)"]),
        (T, "rxmixerset=", ["until tone-amp = HT dev x K,", "or output/input = ratio"]),
        (S, "deemphasis=yes/no *", ["per radio wiring", "(sets K: TABLES.txt)"]),
        (S, "plfilter= *", ["not changed", "(simpleusb.conf)"])]),
      HAM],
     ["* simpleusb.conf settings; changing them needs an Asterisk restart."])

draw("usb-tx-chain", "USB node: transmit audio path (HamVOIP to radio)",
     "Tuned with quick-ref/2-USB-TX.txt. Narrow 2.5 kHz or wide 4.0 kHz, per the radio.",
     [HAM,
      (["HamVOIP simpleusb"], ["simpleusb.conf and", "simpleusb_tune_*.conf"], [],
       [(T, "txmixaset=", ["or txmixbset= (output wired to the radio):", "2.414 to 2.65 kHz on the null file"]),
        (T, "txdsplvl=", ["trim to 2.414 kHz", "(simpleusb_tune_*.conf)"]),
        (S, "preemphasis=yes/no *", ["confirmed by", "two-tone check", "(simpleusb.conf)"])]),
      RADIO_TX],
     ["* simpleusb.conf setting; changing it needs an Asterisk restart."])
