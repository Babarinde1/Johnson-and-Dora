import tkinter as tk
from tkinter import simpledialog, scrolledtext, messagebox
from PIL import Image, ImageDraw, ImageTk
import random, time, math, sys, os, tempfile, threading, subprocess
import brain
import wave
import doll
import queue, json

W, H = 380, 320
KEY = "#010203"
SKIN, HAIR, HOODIE, PANTS = (255, 222, 200), (52, 44, 74), (70, 140, 235), (55, 68, 125)
WHITE, DARK, PINK, WOOD = (250, 250, 255), (35, 43, 58), (115, 190, 255), (145, 105, 75)
VOICE = "en-US-AnaNeural"   # child voice, pitched up to sound baby-like
APP_NAME = "Johnson"
SYSTEM_PROMPT = ("You are Johnson, a cheerful, kind, playful desktop companion. "
                 "Speak naturally and warmly in short, conversational replies. "
                 "You can help with ideas, learning, coding, planning and everyday questions. "
                 "Never pretend to control the computer or know private information you were not given.")

LINES = {
    "idle": ["Hi! I'm Johnson.", "Can we play a game?", "You're doing great!", "I like being with you."],
    "pet": ["Hehe, that tickles!", "Aww, I love you!", "More head pats, please!"],
    "hurt": ["Ouch! You hurt me!", "Waaah! You are so bad!", "My knee! That really hurts!"],
    "angry": ["Hmph! I'm not talking to you.", "You are bad. Say sorry!", "I'm still upset with you."],
    "forgive": "Okay, I forgive you. Don't do it again!",
    "sad": ["Did you forget about me?", "I feel a little lonely."],
    "joke": ["Why do programmers prefer dark mode? Because light attracts bugs!",
             "I told my computer I needed a break. It froze."],
}
APPS = {
    "youtube": "Ohh, you're on YouTube! What are we watching?",
    "instagram": "Instagram? Just five minutes, okay?",
    "linkedin": "LinkedIn time! Looking professional!",
    "whatsapp": "Chatting with friends? Say hi from me!",
    "github": "GitHub! Are we pushing some code?",
    "visual studio code": "Coding in VS Code? You're so smart!",
    "chatgpt": "Asking an AI? I'm right here too!",
    "spotify": "Music time! I love this!",
    "netflix": "Movie time! Where's my popcorn?",
    "gmail": "Checking emails? Good luck!",
}


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def raise_pitch(path, factor):
    """Play a WAV faster so an adult voice sounds like a small child."""
    with wave.open(path, "rb") as w:
        params, frames = w.getparams(), w.readframes(w.getnframes())
    with wave.open(path, "wb") as w:
        w.setparams(params)
        w.setframerate(int(params.framerate * factor))
        w.writeframes(frames)


class Voice:
    offline_only = False
    PLAY = threading.Lock()   # the twins never talk over each other

    def __init__(self, voice=None, pitch="+20Hz", name="Johnson"):
        self.lock, self.latest = Voice.PLAY, 0
        self.voice, self.pitch, self.name = voice or VOICE, pitch, name

    def speak(self, text):
        self.latest += 1
        threading.Thread(target=self.run, args=(text, self.latest), daemon=True).start()

    def run(self, text, number):
        base = os.path.join(tempfile.gettempdir(), f"{self.name}_{os.getpid()}_{number}")
        try:
            if not Voice.offline_only:
                try:
                    import edge_tts
                    edge_tts.Communicate(text, self.voice, pitch=self.pitch, rate="-5%").save_sync(base + ".mp3")
                    with self.lock:
                        if number == self.latest:
                            self.play(base + ".mp3")
                    return
                except Exception as error:
                    print("Online voice unavailable, using offline voice:", error)
            self.offline(text, base + ".wav", number)
        except Exception as error:
            print("Offline voice failed:", error)
        finally:
            for path in (base + ".mp3", base + ".wav"):
                if os.path.exists(path):
                    try:
                        os.remove(path)
                    except OSError:
                        pass

    def offline(self, text, path, number):
        if sys.platform != "win32":
            return
        import winsound
        gender = "Female" if self.name == "Dora" else "Male"
        cmd = ("Add-Type -AssemblyName System.Speech;"
               "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
               f"$s.SelectVoiceByHints('{gender}');$s.Rate=-2;"
               "$s.SetOutputToWaveFile($env:PET_WAV);$s.Speak($env:PET_TEXT);$s.Dispose()")
        subprocess.run(["powershell", "-NoProfile", "-Command", cmd], check=True,
                       env=dict(os.environ, PET_TEXT=text, PET_WAV=path), creationflags=0x08000000)
        raise_pitch(path, 1.3 + int(self.pitch.rstrip("Hz")) / 500)
        with self.lock:
            if number == self.latest:
                winsound.PlaySound(path, winsound.SND_FILENAME)

    def play(self, path):
        if sys.platform == "win32":
            import ctypes
            mci = ctypes.windll.winmm.mciSendStringW
            mci(f'open "{path}" type mpegvideo alias johnson', None, 0, None)
            mci("play johnson wait", None, 0, None)
            mci("close johnson", None, 0, None)
        elif sys.platform == "darwin":
            subprocess.run(["afplay", path])


class Johnson:
    def __init__(self):
        self.root = r = self.make_window()
        r.title("Johnson")
        r.overrideredirect(True)
        r.attributes("-topmost", True)
        bg = KEY
        if sys.platform == "win32":
            r.attributes("-transparentcolor", KEY)
        elif sys.platform == "darwin":
            r.attributes("-transparent", True)
            bg = "systemTransparent"
        r.config(bg=bg)
        self.c = tk.Canvas(r, width=W, height=H, bg=bg, highlightthickness=0)
        self.c.pack()
        self.item = self.c.create_image(0, 0, anchor="nw")
        self.cache, self.voice = {}, Voice()
        self.chat_history = [{"role": "system", "content": SYSTEM_PROMPT}]
        self.chat_window = None
        self.chat_status = None

        self.left, self.right, self.floor = self.work_area()
        self.x, self.y = float(self.right - W), float(self.floor - H)
        self.vy, self.dir, self.fall_from = 0, -1, 0
        self.state, self.until = "wave", time.time() + 5
        self.text, self.text_until = "", 0
        self.perched = self.follow = self.quiet = self.mute = self.dragging = self.skip = False
        self.watch = True
        self.upset, self.catch, self.catch_start = 0, 0, 0
        self.hearts = []
        self.focus_end, self.phase = 0, ""
        self.reminders = []
        now = time.time()
        self.next_water, self.next_battery = now + 2700, now + 60
        self.last_move = self.last_touch = now
        self.next_sad = now + 600
        self.seen, self.seen_at, self.said_app, self.app_wait = "", 0, "", 0
        self.pointer = r.winfo_pointerxy()
        self.frame = 0

        self.c.bind("<ButtonPress-1>", self.press)
        self.c.bind("<B1-Motion>", self.drag)
        self.c.bind("<ButtonRelease-1>", self.release)
        self.c.bind("<Double-Button-1>", lambda _e: self.open_chat())
        self.c.bind("<Button-2>" if sys.platform == "darwin" else "<Button-3>",
                    lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self.target, self.listening, self.awake_until = None, False, 0
        self.heard = queue.Queue()
        self.build_menu()
        self.start_listening()
        self.say("Hi! I'm Johnson! Double-click or right-click me to chat and play.", 7)
        self.tick()
        self.run_loop()

    def make_window(self):
        return tk.Tk()

    def run_loop(self):
        self.root.mainloop()

    def picture(self, state, frame, talking):
        return doll.frame(state, frame, self.perched, talking, (W, H))

    def work_area(self):
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes
            rect = wintypes.RECT()
            ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)
            return rect.left, rect.right, rect.bottom
        return 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight() - 80

    # ---------- talking and actions ----------
    def say(self, text, secs=4, force=False, spoken=None):
        if self.quiet and not force:
            return
        self.text, self.text_until = text, time.time() + secs
        if not self.mute and not self.quiet:
            self.voice.speak(spoken or text)

    def do(self, state, secs, line=None):
        self.state, self.until = state, time.time() + secs
        if line:
            self.say(line)

    def ground(self):
        self.perched = False
        self.y = float(self.floor - H)

    def fun(self, state, secs, line):
        if self.upset:
            self.say(random.choice(LINES["angry"]))
            return
        self.last_touch = time.time()
        self.do(state, secs, line)

    def rest(self, state, secs, line):
        self.ground()
        self.do(state, secs, line)

    def sorry(self):
        self.last_touch = time.time()
        if self.upset:
            self.upset -= 1
            if self.upset:
                self.say("Hmm... say it a little more sweetly.")
                return
            self.do("wave", 4, LINES["forgive"])
        else:
            self.say("Aww, you're sweet!")
        self.add_hearts()

    def add_hearts(self):
        self.hearts += [[random.randint(130, 250), random.randint(110, 180)] for _ in range(6)]

    def build_menu(self):
        m = self.menu = tk.Menu(self.root, tearoff=0)
        add = m.add_command
        add(label="Chat with Johnson", command=self.open_chat)
        for label, action in (("Clap", "clap"), ("Jump", "jump"), ("Sit", "sit"), ("Walk", "walk")):
            add(label=label, command=lambda a=action: self.act(a))
        moves = tk.Menu(m, tearoff=0)
        for word in ("Up", "Down", "Left", "Right", "Top left", "Top right",
                     "Bottom left", "Bottom right", "Middle", "Come here"):
            moves.add_command(label=word, command=lambda w=word.lower(): self.answer("go " + w.replace("come ", "")))
        m.add_cascade(label="Move", menu=moves)
        add(label="Listen for my name (on/off)", command=self.toggle_listening)
        add(label="Wave", command=lambda: self.fun("wave", 4, "Hey! What's up?"))
        add(label="Dance", command=lambda: self.fun("dance", 8, "Dance party!"))
        add(label="Give a snack", command=self.snack)
        add(label="Say sorry", command=self.sorry)
        games = tk.Menu(m, tearoff=0)
        for choice in ("Rock", "Paper", "Scissors"):
            games.add_command(label="Play " + choice, command=lambda ch=choice: self.rps(ch))
        games.add_command(label="Guess my number", command=self.guess)
        games.add_command(label="Catch me!", command=self.start_catch)
        m.add_cascade(label="Games", menu=games)
        m.add_separator()
        add(label="Sit on chair", command=lambda: self.rest("sit", 60, "My comfy chair!"))
        add(label="Go to bed", command=lambda: self.rest("sleep", 600, "I brought my bed. Good night!"))
        add(label="Get down / Wake up", command=self.get_up)
        add(label="Tell me a joke", command=lambda: self.say(random.choice(LINES["joke"]), 8, True))
        add(label="What time is it?", command=lambda: self.say(time.strftime("It's %I:%M %p."), 5, True))
        add(label="Start focus timer (25 min)", command=self.start_focus)
        add(label="Stop focus timer", command=self.stop_focus)
        add(label="Set a reminder...", command=self.add_reminder)
        m.add_separator()
        for attr, label in (("follow", "Follow my mouse"), ("watch", "App comments"),
                            ("mute", "Mute"), ("quiet", "Quiet mode")):
            add(label=label + " (on/off)", command=lambda a=attr, n=label: self.toggle(a, n))
        add(label="Offline voice (on/off)", command=self.toggle_offline)
        add(label="Goodbye", command=self.root.destroy)

    def toggle(self, name, label):
        setattr(self, name, not getattr(self, name))
        if name == "follow":
            self.ground()
        self.say(f"{label}: {'on' if getattr(self, name) else 'off'}", force=True)

    def toggle_offline(self):
        Voice.offline_only = not Voice.offline_only
        self.say("Offline voice on." if Voice.offline_only else "Online voice on.", force=True)

    def get_up(self):
        self.ground()
        self.do("wave", 3, "I'm up!")

    def snack(self):
        self.upset = 0
        self.last_touch = time.time()
        self.do("eat", 6, "Yum! That was delicious!")

    def rps(self, mine):
        if self.upset:
            self.say("No games until you say sorry!")
            return
        self.last_touch = time.time()
        hers = random.choice(["Rock", "Paper", "Scissors"])
        beats = {"Rock": "Scissors", "Paper": "Rock", "Scissors": "Paper"}
        if mine == hers:
            self.do("wave", 4, f"I chose {hers}. It's a tie!")
        elif beats[mine] == hers:
            self.do("sad", 5, f"I chose {hers}. You win... no fair!")
        else:
            self.do("dance", 5, f"I chose {hers}. Yay, I win!")

    def guess(self):
        if self.upset:
            self.say("No games until you say sorry!")
            return
        secret = random.randint(1, 10)
        for left in (2, 1, 0):
            n = simpledialog.askinteger("Johnson", "Guess my number (1-10)",
                                        parent=self.root, minvalue=1, maxvalue=10)
            if n is None:
                return
            if n == secret:
                self.do("dance", 5, "You got it! You're a genius!")
                return
            if left:
                self.say("Too low!" if n < secret else "Too high!")
                self.root.update()
        self.do("wave", 5, f"It was {secret}. Try again!")

    def start_catch(self):
        if self.upset:
            self.say("No games until you say sorry!")
            return
        self.catch, self.catch_start = 5, time.time()
        self.say("Click me five times. Catch me if you can!")
        self.jump()

    def jump(self):
        self.x = random.randint(self.left, max(self.left, self.right - W))
        top = max(0, self.floor - H)
        self.y = random.randint(top // 3, top)
        self.perched, self.state = True, "perch"

    def start_focus(self):
        self.phase, self.focus_end = "Focus", time.time() + 1500
        self.rest("sit", 1500, "Let's focus together. You've got this!")

    def stop_focus(self):
        self.phase, self.focus_end = "", 0
        self.do("idle", 2)

    def add_reminder(self):
        mins = simpledialog.askinteger("Johnson", "Remind you in how many minutes?",
                                       parent=self.root, minvalue=1, maxvalue=1440)
        if not mins:
            return
        what = simpledialog.askstring("Johnson", "What should I remind you about?", parent=self.root)
        if what:
            self.reminders.append((time.time() + mins * 60, what))
            self.say("Got it! I'll remind you.", force=True)

    # ---------- AI conversation ----------
    def open_chat(self):
        if self.chat_window is not None and self.chat_window.winfo_exists():
            self.chat_window.deiconify()
            self.chat_window.lift()
            return
        win = self.chat_window = tk.Toplevel(self.root)
        win.title("Chat with Johnson")
        win.geometry("430x560")
        win.minsize(360, 420)
        win.configure(bg="#eef6ff")
        header = tk.Frame(win, bg="#2469a8", padx=14, pady=12)
        header.pack(fill="x")
        tk.Label(header, text="Johnson", bg="#2469a8", fg="white",
                 font=("Segoe UI", 17, "bold")).pack(anchor="w")
        tk.Label(header, text="Your little desktop companion", bg="#2469a8", fg="#dceeff",
                 font=("Segoe UI", 9)).pack(anchor="w")
        transcript = scrolledtext.ScrolledText(win, wrap=tk.WORD, state="disabled",
                    font=("Segoe UI", 10), bg="white", fg="#26364a", padx=12, pady=12,
                    relief="flat", borderwidth=0)
        transcript.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        transcript.tag_config("you", foreground="#1766a6", font=("Segoe UI", 10, "bold"))
        transcript.tag_config("johnson", foreground="#16805d", font=("Segoe UI", 10, "bold"))
        transcript.tag_config("system", foreground="#758397", font=("Segoe UI", 9, "italic"))
        self.chat_status = tk.StringVar(value="Ready to chat")
        tk.Label(win, textvariable=self.chat_status, bg="#eef6ff", fg="#60758c",
                 font=("Segoe UI", 8)).pack(anchor="w", padx=14)
        entry_row = tk.Frame(win, bg="#eef6ff", padx=12, pady=10)
        entry_row.pack(fill="x")
        entry = tk.Entry(entry_row, font=("Segoe UI", 11), relief="solid", bd=1)
        entry.pack(side="left", fill="x", expand=True, ipady=9, padx=(0, 7))
        send = tk.Button(entry_row, text="Send", bg="#2469a8", fg="white", activebackground="#18588f",
                         activeforeground="white", relief="flat", padx=14, pady=8,
                         command=lambda: self.send_chat(entry, transcript, send))
        send.pack(side="right")
        entry.bind("<Return>", lambda _e: self.send_chat(entry, transcript, send))
        footer = tk.Frame(win, bg="#eef6ff")
        footer.pack(fill="x", padx=12, pady=(0, 10))
        tk.Button(footer, text="🎤 Voice input", command=lambda: self.voice_input(entry),
                  relief="flat", bg="#d9eaff", fg="#174d7b", padx=10, pady=6).pack(side="left")
        tk.Button(footer, text="Clear chat", command=lambda: self.clear_chat(transcript),
                  relief="flat", bg="#d9eaff", fg="#174d7b", padx=10, pady=6).pack(side="right")
        self._chat_write(transcript, "Johnson", "Hey! I'm Johnson. What's on your mind?", "johnson")
        entry.focus_set()
        win.protocol("WM_DELETE_WINDOW", win.withdraw)

    def _chat_write(self, widget, who, message, tag):
        if not widget.winfo_exists():
            return
        widget.configure(state="normal")
        widget.insert(tk.END, who + "\n", tag)
        widget.insert(tk.END, message.strip() + "\n\n")
        widget.configure(state="disabled")
        widget.see(tk.END)

    def send_chat(self, entry, transcript, send_button):
        message = entry.get().strip()
        if not message:
            return
        entry.delete(0, tk.END)
        self._chat_write(transcript, "You", message, "you")
        self.chat_history.append({"role": "user", "content": message})
        self.last_touch = time.time()
        self.do("wave", 2)
        reply = self.answer(message)
        self._chat_write(transcript, "Johnson", reply, "johnson")

    def act(self, action):
        if action == "up":
            self.get_up()
            return
        if self.upset:
            self.say(random.choice(LINES["angry"]))
            return
        self.last_touch = self.last_move = time.time()
        self.catch, self.target = 0, None
        self.ground()
        if action == "stop":
            self.follow = False
            self.do("idle", 5)
            return
        self.do(action, {"sleep": 600, "sit": 60, "dance": 8, "walk": 8}.get(action, 4))

    def move_to(self, where, far):
        top, right = 0, self.right - W
        bottom = self.floor - H
        x, y = self.x, self.y
        step_x = self.right if far else 300
        step_y = self.floor if far else 220
        if "left" in where:
            x -= step_x
        if "right" in where:
            x += step_x
        if "up" in where or "top" in where:
            y -= step_y
        if "down" in where or "bottom" in where:
            y += step_y
        if any(w in where for w in ("middle", "center", "centre")):
            x, y = (self.left + right) / 2, bottom / 2
        if "here" in where:
            px, py = self.root.winfo_pointerxy()
            x, y = px - W / 2, py - H / 2
        self.target = (min(max(x, self.left), right), min(max(y, top), bottom))
        self.catch, self.follow, self.perched = 0, False, False
        self.last_touch = self.last_move = time.time()
        self.do("walk", 60)

    # ---------- listening for "Johnson" ----------
    def toggle_listening(self):
        if self.listening:
            self.listening = False
            self.say("I stopped listening.", force=True)
        else:
            self.start_listening()

    def start_listening(self):
        self.listening = True
        threading.Thread(target=self.listen_loop, daemon=True).start()

    def listen_loop(self):
        try:
            import sounddevice, vosk
            model = vosk.Model(lang="en-us")
            rate = int(sounddevice.query_devices(kind="input")["default_samplerate"])
            rec = vosk.KaldiRecognizer(model, rate)
            sound = queue.Queue()
            with sounddevice.RawInputStream(samplerate=rate, blocksize=rate // 4, dtype="int16", channels=1,
                                            callback=lambda data, *a: sound.put(bytes(data))):
                self.heard.put(("status", "I'm listening. Say Johnson!"))
                while self.listening:
                    if rec.AcceptWaveform(sound.get()):
                        self.heard.put(("words", json.loads(rec.Result()).get("text", "")))
        except Exception as error:
            self.listening = False
            print("Listening failed:", error)
            self.heard.put(("status", "I can't use the microphone. Check the setup steps."))

    def hear(self):
        while not self.heard.empty():
            kind, text = self.heard.get()
            now = time.time()
            if kind == "status":
                self.say(text, 3, True)
            elif text and now > self.text_until:   # ignore his own voice
                text = text.replace("john son", "johnson")
                called = "johnson" in text
                if called or now < self.awake_until:
                    command = text.split("johnson", 1)[-1].strip() if called else text
                    self.awake_until = now + 12
                    self.answer(command or "johnson")

    def answer(self, message):
        text, action, data = brain.reply(message)
        if action == "sorry":
            upset = self.upset
            self.sorry()
            if upset > 1:
                return "Hmm... say it a little more sweetly."
            return LINES["forgive"] if upset else "Aww, you're sweet!"
        if self.upset and action not in (None, "remind"):
            text, action = "Hmph! Say sorry first.", None
        if action == "remind":
            self.reminders.append((time.time() + data[0] * 60, data[1]))
        elif action == "move":
            self.move_to(*data)
        elif action:
            self.act(action)
        self.say(text, 7, True)
        return text

    def clear_chat(self, transcript):
        self.chat_history = [{"role": "system", "content": SYSTEM_PROMPT}]
        transcript.configure(state="normal")
        transcript.delete("1.0", tk.END)
        transcript.configure(state="disabled")
        self._chat_write(transcript, "Johnson", "Fresh start! What shall we talk about?", "johnson")

    def voice_input(self, entry):
        def listen():
            try:
                import speech_recognition as sr
                recognizer = sr.Recognizer()
                with sr.Microphone() as source:
                    self.root.after(0, lambda: self.chat_status.set("Listening... speak now"))
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=12)
                phrase = recognizer.recognize_google(audio)
                self.root.after(0, lambda: (entry.delete(0, tk.END), entry.insert(0, phrase), self.chat_status.set("Voice captured — press Send")))
            except ImportError:
                self.root.after(0, lambda: messagebox.showinfo("Voice input", "Install SpeechRecognition and PyAudio to use the microphone: pip install SpeechRecognition PyAudio"))
            except Exception:
                self.root.after(0, lambda: self.chat_status.set("I couldn't hear that. Try again or type your message."))
        threading.Thread(target=listen, daemon=True).start()

    # ---------- Windows info ----------
    def check_app(self):
        if sys.platform != "win32" or not self.watch:
            return
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = wintypes.HWND
        u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        buf = ctypes.create_unicode_buffer(300)
        u.GetWindowTextW(u.GetForegroundWindow(), buf, 300)
        title = buf.value
        if not title or title in ("Johnson", "Chat with Johnson", "tk", "Program Manager"):
            return
        low, now = title.lower(), time.time()
        name = next((k for k in APPS if k in low), title.split(" - ")[-1][:30])
        if name != self.seen:
            self.seen, self.seen_at = name, now
        elif now - self.seen_at > 3 and name != self.said_app and now > self.app_wait:
            self.said_app, self.app_wait = name, now + 20
            # unknown app names are shown on screen but never sent to the voice service
            self.say(APPS.get(name, f"Ooh, you're using {name}!"), 6,
                     spoken=APPS.get(name, "Ooh, what are you doing now?"))

    def check_battery(self):
        if sys.platform != "win32":
            return
        import ctypes
        s = (ctypes.c_ubyte * 12)()
        ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s))
        if s[0] == 0 and s[2] <= 20:
            self.say("Battery is low! Please plug in the charger.", 8)

    # ---------- mouse ----------
    def press(self, e):
        self.start, self.offset = (e.x_root, e.y_root), (e.x, e.y)
        self.dragging = self.skip = False

    def drag(self, e):
        if abs(e.x_root - self.start[0]) + abs(e.y_root - self.start[1]) > 6:
            self.dragging, self.state = True, "drag"
            self.x, self.y = e.x_root - self.offset[0], e.y_root - self.offset[1]

    def release(self, e):
        if self.skip:
            return
        self.last_touch = time.time()
        if self.dragging:
            self.dragging = False
            if self.y < self.floor - H - 30:
                self.perched = True
                self.do("perch", 0, "Ooh, nice seat! I'll sit right here.")
            else:
                self.ground()
                self.do("idle", 3, "I'm on the ground.")
        elif self.catch:
            self.catch -= 1
            if self.catch:
                self.jump()
                self.say(f"{self.catch} more to go!")
            else:
                self.ground()
                self.do("dance", 6, f"You caught me in {int(time.time() - self.catch_start)} seconds!")
        elif self.upset or self.state == "cry":
            self.sorry()
        else:
            self.add_hearts()
            self.do("wave", 3, random.choice(LINES["pet"]))

    def push(self, e):
        if self.perched and not self.catch:
            self.skip, self.perched = True, False
            self.vy, self.fall_from = 0, self.y
            self.do("fall", 0, "Aaaah!")

    # ---------- brain ----------
    def think(self):
        now = time.time()
        self.hear()
        p = self.root.winfo_pointerxy()
        if p != self.pointer:
            if self.state == "sleep" and now - self.last_move > 180:
                self.do("wave", 4, "Yay, you're back!")
            self.pointer, self.last_move = p, now

        if self.phase and now >= self.focus_end:
            if self.phase == "Focus":
                self.phase, self.focus_end = "Break", now + 300
                self.do("dance", 10)
                self.say("Great work! Take a five minute break.", 8, True)
            else:
                self.stop_focus()
                self.say("Break is over. Ready for another round?", 8, True)
        for item in self.reminders[:]:
            if now >= item[0]:
                self.reminders.remove(item)
                self.do("wave", 10)
                self.say("Reminder: " + item[1], 15, True)
        if now >= self.next_water:
            self.next_water = now + 2700
            self.say("Time to drink some water!", 8)
        if now >= self.next_battery:
            self.next_battery = now + 300
            self.check_battery()
        calm = self.state not in ("sleep", "cry", "drag", "fall") and now > self.text_until
        if calm and self.frame % 25 == 0 and not self.catch:
            self.check_app()
        if calm and now >= self.next_sad and now - self.last_touch > 600:
            self.next_sad = now + 600
            self.do("sad", 8, random.choice(LINES["sad"]))

        if self.state == "drag" or self.catch:
            self.target = None
            return
        if self.state == "fall":
            self.vy += 2
            self.y += self.vy
            if self.y >= self.floor - H:
                self.ground()
                if self.y - self.fall_from > 40:
                    self.upset = 3
                    self.do("cry", 8, random.choice(LINES["hurt"]))
                else:
                    self.do("idle", 3, "Phew, I'm okay!")
            return
        if self.target:
            dx, dy = self.target[0] - self.x, self.target[1] - self.y
            gap = math.hypot(dx, dy)
            if gap > 8:
                self.x += dx / gap * 8
                self.y += dy / gap * 8
                self.state, self.until = "walk", now + 1
            else:
                self.x, self.y = self.target
                self.target = None
                self.perched = self.y < self.floor - H - 30
                self.do("perch" if self.perched else "idle", 30)
            return
        if self.follow and not self.perched and not self.phase and self.state in ("idle", "walk"):
            gap = p[0] - (self.x + W / 2)
            self.state = "walk" if abs(gap) > 90 else "idle"
            self.dir = 1 if gap > 0 else -1
            self.until = now + 1
        elif now > self.until:
            if self.upset:
                self.do("angry", 20, random.choice(LINES["angry"]))
            elif self.perched:
                self.state = "perch"
            elif self.phase:
                self.state = "sit"
            elif now - self.last_move > 180:
                self.rest("sleep", 600, "So sleepy... I'm bringing my bed.")
            else:
                s = random.choice(["idle", "idle", "walk", "walk", "wave", "sit"])
                self.dir = random.choice([-1, 1])
                self.do(s, random.uniform(4, 9))
                if s == "idle" and random.random() < 0.6:
                    self.say(random.choice(LINES["idle"]))

        if self.state == "walk":
            self.x += 3 * self.dir
            if self.x < self.left:
                self.x, self.dir = self.left, 1
            if self.x > self.right - W:
                self.x, self.dir = self.right - W, -1

    # ---------- 3D style drawing ----------
    def ball(self, x, y, rx, ry, color):
        key = (rx, ry, color)
        if key not in self.cache:
            w, h = rx * 4, ry * 4
            img = Image.new("RGBA", (w, h))
            d = ImageDraw.Draw(img)
            d.ellipse((0, 0, w - 1, h - 1), fill=mix(color, DARK, 0.55))
            for i in range(14):
                t = i / 13
                sw, sh = (w - 6) * (1 - 0.7 * t), (h - 6) * (1 - 0.7 * t)
                cx, cy = w / 2 - w * 0.13 * t, h / 2 - h * 0.15 * t
                shade = mix(mix(color, DARK, 0.22), mix(color, WHITE, 0.45), t)
                d.ellipse((cx - sw / 2, cy - sh / 2, cx + sw / 2, cy + sh / 2), fill=shade)
            self.cache[key] = img.resize((rx * 2, ry * 2), Image.LANCZOS)
        s = self.cache[key]
        self.img.paste(s, (int(x - rx), int(y - ry)), s)

    def limb(self, a, b, color, r):
        for i in range(7):
            t = i / 6
            self.ball(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, r, r, color)

    def box(self, coords, color, radius):
        self.d.rounded_rectangle(coords, radius, fill=color, outline=DARK, width=2)

    def curve(self, pts, color=DARK, width=3):
        self.d.line(pts, fill=color, width=width, joint="curve")

    def draw(self):
        s, f = self.state, self.frame
        talking = time.time() < self.text_until
        self.img = self.picture(s, f, talking)
        self.d = ImageDraw.Draw(self.img)
        cx, hy = W // 2, 150
        if s == "sleep":
            self.box((cx - 95, 250, cx + 95, 312), (155, 208, 255), 22)

        solid = self.img.getchannel("A").point(lambda a: 255 if a > 127 else 0)
        self.img.putalpha(solid)
        self.photo = ImageTk.PhotoImage(self.img)
        self.c.itemconfig(self.item, image=self.photo)

        # text effects
        self.c.delete("fx")
        if s == "sleep":
            for i in range(3):
                t = (f + i * 20) % 60
                self.c.create_text(cx + 80 + t * 0.4, hy - 20 - t, text="z", fill="#7a6ff0",
                                   font=("Arial", 10 + t // 6, "bold"), tags="fx")
        for h in self.hearts:
            h[1] -= 3
            self.c.create_text(h[0], h[1], text="♥", fill="#ff6f9f", font=("Arial", 22), tags="fx")
        self.hearts = [h for h in self.hearts if h[1] > 50]
        if talking:
            self.bubble(self.text, 38)
        if self.phase:
            left = max(0, int(self.focus_end - time.time()))
            self.bubble(f"{self.phase} {left // 60:02}:{left % 60:02}", 90 if talking else 38)

    def bubble(self, text, y):
        t = self.c.create_text(W // 2, y, text=text, width=260, justify="center",
                               fill="#3c2330", font=("Comic Sans MS", 11, "bold"), tags="fx")
        x1, y1, x2, y2 = self.c.bbox(t)
        self.c.create_rectangle(x1 - 10, y1 - 6, x2 + 10, y2 + 6, fill="#fff8ef",
                                outline="#ff6f9f", width=2, tags="fx")
        self.c.tag_raise(t)

    def tick(self):
        self.frame += 1
        self.think()
        self.draw()
        self.root.geometry(f"{W}x{H}+{int(self.x)}+{int(self.y)}")
        self.root.after(40, self.tick)


if __name__ == "__main__":
    import family
    family.main()