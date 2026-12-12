README - analog audio-level calibration kit (tools, tones and step files)

What is in it
  QUICK-REFERENCE.txt   one short line per step for all four chains
  MMDVM-TX-steps.txt    steps for the MMDVM analog FM nodes, transmit side
  MMDVM-RX-steps.txt    steps for the MMDVM analog FM nodes, receive side (per node)
  USB-TX-steps.txt      steps for the simpleusb (HamVOIP) analog FM nodes, transmit side
  USB-RX-steps.txt      steps for the simpleusb (HamVOIP) analog FM receivers (per node)
  TONE-SOURCE.txt       what the receive-side tone source must be, the frequency-correction factors, and why DTMF cannot be used on the USB nodes
  mmdvm-tx-tables.pdf   table 1 = ExtAudioBoost from the FMTXLevel result, table 2 = starting TXAudioGain
  diagrams/             eight audio-chain block diagrams (PDF): mmdvm-tx-chain, mmdvm-rx-chain, usb-tx-chain,
                        usb-rx-chain, each as a simple overview and a -detailed version. diagrams/src/ holds the Python
                        programs that draw them and the tables PDF (see "Rebuilding the PDFs")
  tools/                test_deviation_meter.py (live FM deviation meter; test_deviation_meter.README.txt), hamvoip_step_tones.sh,
                        make_step_tones.py, make_ref_tone.py, two_tone_calc.py, two_tone_read.py, usrp_level_stepper.py, usrp_pcap_level.py,
                        usrp_testnode.sh and usrp_testnode.rpt (temporary receive test node 1990)
  rx-working-dir/       RX-INSTRUCTIONS.txt (the receive calibration steps: test node 1990 for every node, 53.07 by ratio) and RESEARCH.txt (the sources and checks behind them)
                        rx-working-dir/RX-CHEATSHEET.txt is the short RX cheat sheet; RX-INSTRUCTIONS.txt keeps the full steps and the tables
  tones/                reference tones and two-tone files (1004 Hz, 5795 / 9271 / 9600 peak), plus
                        tones/steps-wide/ and tones/steps-narrow/ (stepped tones for hamvoip_step_tones.sh)

How the nodes are calibrated now
  Widths: narrow 2.5 kHz = 446.325, 444.0, 145.13 and their remote receivers 1301 and 1302. Wide 4.0 kHz = 146.97, 224.06, 53.07 (TX 403982, RX 1102), 147.42 (radio is wide; TX held at narrow 2.5 kHz, level 43, because deviation clips at 2.93 kHz - 2026-12-12, on-site fix).
  Reference: a 1004 Hz tone at 9600 peak in HamVOIP = the node's target deviation. A 1004 Hz tone at the carrier null is 2.404826 x 1004 Hz = 2.414 kHz deviation.
  Transmit: the MMDVM FMTXLevel is set with MMDVMCal and the SDR carrier null; everything else is read with tools/test_deviation_meter.py (the reference file reads 2.414 kHz, the 9600 file reads the target).
  The step-tone ladders and the live stepper stay in use for the MMDVM TXAudioGain trim.
  Receive: rx-working-dir/RX-INSTRUCTIONS.txt. The HT's 1000 Hz tone deviation D is read with the meter; the node is linked to test node 1990 on its own Pi and tools/usrp_pcap_level.py --listen 34090 reads the level R; the RX gain is set until R = D x K. 53.07 (6 m, 1750 Hz only) keeps the ratio method. DTMF is not used on the USB nodes.
  Requirements before receive work on the MMDVM nodes: MaxDevLevel=0 in [FM] and exactly one CTCSSLevel= line.

Get it onto a Pi, and update it later
  First time:   git clone https://github.com/z28cueball/tuning-tools.git        (public repository)
  Later:        cd <clone folder>           (<clone folder> = the folder git clone created)
                git pull
  The tools find the tones relative to their own location, so the clone can be anywhere and the tools can be run from any folder.
  Asterisk needs the full path of a tone file (without .sln), for example <clone folder>/tones/ref-wide-1004Hz-5795.
  Asterisk must be able to read the clone folder; which user Asterisk runs as on HamVOIP 2022 is unverified.

Rebuilding the PDFs
  The tables PDF and the eight diagrams are drawn by Python programs in diagrams/src/ (they need matplotlib). From the repository folder:
  # Rebuild mmdvm-tx-tables.pdf (written into the repository folder)
  python3 diagrams/src/make_tables.py

  # Rebuild the four detailed diagrams and the four simple diagrams (written into diagrams/)
  python3 diagrams/src/make_diagrams.py
  python3 diagrams/src/make_simple_diagrams.py
  The programs also write PNG copies next to the PDFs; the repository keeps the PDFs only (.gitignore excludes the PNGs).

Tool changes in this revision (tested on synthetic data on 2026-12-11, not yet on a live node)
  usrp_pcap_level.py   new --tone HZ option (repeat it for two tones): measures the level at that frequency only, so it can read 941 / 1336 Hz DTMF, 1750 Hz or the 504 / 2016 Hz pair that the old tone-finding mode got wrong.
  two_tone_read.py     new modes tx-dev (verdict from two meter readings, no SDR dB) and rx-dev (receive verdict normalised by the source's measured deviation, so a flat or a pre-emphasised source both work).

Open items (not done)
  - usrp_level_stepper.py and hamvoip_step_tones.sh still describe the null as the SDR carrier null; they work unchanged with the meter (the step where it reads 2.414 kHz is the null step), but their header comments were not rewritten.
  - The meter has no input for the USRP capture, and usrp_pcap_level.py has no deviation output: the receive calibration combines the two by hand.
  - The expected values in two_tone_read.py come from filter coefficients in the source code, not measurement; rx-dev is untested on a real receiver.
  - The USB RX ratio method needs two readings on different frequencies; with one dongle the source has to be re-keyed between them. A two-dongle option in the meter (input and output together) does not exist.
  - Receive frequencies of the USB repeaters and the PL tones the radios decode are not in the configs; they are marked in USB-RX-steps.txt where they are an assumption.

Secrets
  "The 2026-12-11 grab", used in the step files, means a copy of the nodes' configuration files taken on 2026-12-11. It is
  kept outside this repository and none of it is in here.
  Nothing in this repository is a password, key, token or node configuration. Do not add config files, grab archives,
  passwords or tokens to it (this repository is public).

Background processes
  None of the tools leaves anything running after it finishes (Python may leave __pycache__ folders, which .gitignore excludes from git). hamvoip_step_tones.sh does not drop or relink links; it prints those commands. usrp_testnode.sh starts nothing; test node 1990 is part of Asterisk until "usrp_testnode.sh remove". usrp_pcap_level.py --listen runs until Ctrl-C. test_deviation_meter.py runs rtl_fm as a child process and stops it when you press Ctrl-C.
