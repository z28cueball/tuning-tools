tuning-tools - analog FM audio-level calibration for AllStar (HamVOIP) nodes: MMDVM board nodes and simpleusb (USB interface) nodes

Layout
  quick-ref/     WHAT to do: one file per chain, one short line per step
  how-to/        HOW to do it: same file names and step numbers; each step repeats the quick-ref line, then a, b, c...
                 how-to/TABLES.txt holds the K multipliers, ratio targets, meter values and two-tone ratios
  RESEARCH.txt   the proof behind the process (source code, measurements, what is not verified)
  mmdvm-tx-tables.pdf   table 1 = ExtAudioBoost from FMTXLevel, table 2 = starting TXAudioGain (MMDVM TX steps 3 and 4)
  diagrams/      the four audio chains, simple and -detailed (PDF); diagrams/src/ draws them and the tables PDF
  tones/         1004 Hz null files (ref-narrow-1004Hz-9271, ref-wide-1004Hz-5795), the 9600 file (ref-level-1004Hz-9600),
                 the two-tone files (504 Hz and 2016 Hz), and the ladders tones/steps-narrow/ and tones/steps-wide/
  tools/         test_deviation_meter.py (FM deviation meter, rtl_fm; see test_deviation_meter.README.txt)
                 usrp_testnode.sh + usrp_testnode.rpt (adds / removes receive test node 1990)
                 usrp_pcap_level.py (reads tone-amp from the test node or a tcpdump capture)
                 two_tone_read.py + two_tone_calc.py (emphasis check; filter math)
                 hamvoip_step_tones.sh, make_step_tones.py, usrp_level_stepper.py (MMDVM TXAudioGain ladder and live stepper)
                 make_ref_tone.py (makes a tone file)

Chains, in order
  1-MMDVM-TX            transmit level, MMDVM board node
  2-USB-TX              transmit level, simpleusb node
  3-MMDVM-RX            receive level, MMDVM board node (USRP test node)
  4-USB-RX              receive level, simpleusb node (USRP test node)
  5-RX-RATIO            receive level of a simpleusb repeater by input/output ratio (when the test node can't be used, e.g. 1750 Hz only)
  6-MMDVM-LOCAL-REPEAT  repeat level of an MMDVM node that repeats in the firmware (LinkMode=0)
  Do a node's TX before its RX. Bandwidth: 2.5 kHz narrow, 4.0 kHz wide; use the node's radio bandwidth.

Get it onto a Pi and the SDR computer, and update it later
  # first time (public repository); creates the folder tuning-tools = <clone folder> in the how-to files
  git clone https://github.com/z28cueball/tuning-tools.git

  # later, inside <clone folder>
  git pull
  The tools find the tones relative to their own folder. Asterisk needs the full path of a tone file, without .sln,
  and must be able to read the clone folder.

Rebuilding the PDFs (needs matplotlib)
  # tables PDF (written to the repository folder)
  python3 diagrams/src/make_tables.py

  # detailed and simple diagrams (written to diagrams/)
  python3 diagrams/src/make_diagrams.py
  python3 diagrams/src/make_simple_diagrams.py
  PNG copies are written too; .gitignore keeps them out of git.

Background processes
  None of the tools leaves anything running. The meter runs rtl_fm as a child and stops it on Ctrl-C. usrp_pcap_level.py --listen
  runs until Ctrl-C. usrp_testnode.sh starts nothing; node 1990 stays in Asterisk until "usrp_testnode.sh remove".
  hamvoip_step_tones.sh never drops or relinks links. MMDVMCal keeps the transmitter keyed until <space> is pressed again.

Secrets
  Nothing here is a password, key, token or node configuration. Don't add config files, grab archives, passwords or tokens
  (this repository is public).
