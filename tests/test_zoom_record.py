"""zoom_record.sh's silent-Zoom alarm (watch) and lib/zoom_level.py, on fake recordings.

A writer process stands in for zoom_audio: it appends float32 PCM in real time following a script (tone / zeros /
stall), and its pid goes in pids, as the recorder's does. watch runs with a 2-s cadence over a 4-s window, no
notification and no mail. Run: .venv/bin/python -m pytest tests/test_zoom_record.py (about 1.5 min)."""
import math, os, struct, subprocess, sys, tempfile, time, unittest

LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib")
sys.path.insert(0, LIB)
import zoom_level  # noqa: E402

WRITER = r"""
import math, struct, sys, time
path, plan = sys.argv[1], sys.argv[2]          # plan: "tone:8,zero:8,stall:6,tone:8"
f = open(path, "ab", buffering=0); t = 0
for step in plan.split(","):
    kind, secs = step.split(":")
    for _ in range(int(float(secs) * 4)):        # 0.25-s chunks, in real time
        if kind != "stall":
            n = 12000
            f.write(struct.pack("<%df" % n, *[(0.1 * math.sin(2 * math.pi * 440 * (t + i) / 48000) if kind == "tone" else 0.0)
                                              for i in range(n)]))
            t += n
        time.sleep(0.25)
time.sleep(60)                                   # stay "running" until the test stops us
"""


def f32(path, parts):
    with open(path, "wb") as f:
        for kind, secs in parts:
            n = int(secs * 48000)
            f.write(struct.pack("<%df" % n, *[(0.1 * math.sin(2 * math.pi * 440 * i / 48000) if kind == "tone" else 0.0)
                                              for i in range(n)]))


class Level(unittest.TestCase):
    def test_tone_and_silence(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "z.f32")
            f32(p, [("tone", 1), ("zero", 1)])
            peak, rms, secs = zoom_level.level(p, 0, 192000)
            self.assertAlmostEqual(peak, -20.0, delta=0.2)
            self.assertAlmostEqual(secs, 1.0)
            peak, rms, secs = zoom_level.level(p, 192000)
            self.assertEqual(peak, float("-inf"))
            self.assertEqual(zoom_level.level(p, 10 ** 9)[2], 0.0)       # past the end: nothing


class Watch(unittest.TestCase):
    def run_watch(self, plan, mic=False, frame_text=None, secs=None):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "win"))
        w = subprocess.Popen([sys.executable, "-c", WRITER, os.path.join(d, "zoom.f32"), plan])
        open(os.path.join(d, "pids"), "w").write(f"{w.pid}\n")
        if mic:   # you, talking loudly the whole time: must not make a silent Zoom track look fine
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=60", "-ar", "48000", "-ac", "1",
                            "-c:a", "aac", "-b:a", "96k", "-f", "adts", os.path.join(d, "mic.aac")], check=True)
        if frame_text:
            from PIL import Image, ImageDraw, ImageFont
            im = Image.new("RGB", (900, 300), "black")
            ImageDraw.Draw(im).text((40, 110), frame_text, fill="white",
                                    font=ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 48))
            im.save(os.path.join(d, "win", "120000.jpg"))
        env = dict(os.environ, R2R_WATCH_SECS="2", R2R_WINDOW_SECS="4", R2R_ALERT_NOTIFY="0", R2R_ALERT_MAIL="0", R2R_ASSUME_MEETING="1",
                   R2R_ALERT_TO="")
        total = secs or sum(float(s.split(":")[1]) for s in plan.split(",")) + 3   # +3: the writer then stalls
        wa = subprocess.Popen(["zsh", os.path.join(LIB, "zoom_record.sh"), "watch", d, "--root", d], env=env)
        time.sleep(total)
        w.kill(); w.wait()
        wa.wait(timeout=15)                         # the recorder is gone -> watch ends by itself
        read = lambda n: open(os.path.join(d, n)).read() if os.path.exists(os.path.join(d, n)) else ""
        return read("alerts.log"), read("watch.log")

    def test_healthy_meeting_no_alarm(self):
        alerts, log = self.run_watch("tone:14", secs=12)   # end before the fake writer stalls
        self.assertEqual(alerts, "", log)
        self.assertIn("watch ends", log)

    def test_silence_alarms_once_then_recovers(self):
        alerts, log = self.run_watch("tone:8,zero:9,tone:9", secs=25)   # end before the writer stalls (that is a second, stuck alarm)
        self.assertEqual(alerts.count("others not heard"), 1, alerts + log)
        self.assertIn("silent for", alerts)
        self.assertIn("audio back", alerts)

    def test_dead_from_the_start_alarms_with_mic_speech(self):
        # 2.12 15:38: Zoom never played anything, only the user's mic had speech -> must alarm, and say so
        alerts, log = self.run_watch("zero:10", mic=True)
        self.assertIn("others not heard", alerts, log)
        self.assertIn("Your mic is picking you up", alerts)

    def test_stuck_recorder_alarms(self):
        alerts, log = self.run_watch("tone:6,stall:8")
        self.assertIn("recorder is stuck", alerts, log)

    def test_join_audio_on_screen_alarms_even_with_sound(self):
        alerts, log = self.run_watch("tone:8", frame_text="Join audio")
        self.assertIn("Join audio", alerts, log)

    def test_personalized_audio_is_mentioned(self):
        alerts, log = self.run_watch("zero:8", frame_text="Personalized audio: on")
        self.assertIn("Personalized audio", alerts, log)


if __name__ == "__main__":
    unittest.main()
