"""Johnson and Dora: twins who talk to each other and miss their daddy."""
import random
import re
import time
import tkinter as tk

import mochi

NEGLECT_MINUTES = 5      # they cry if Daddy gives no attention for this long
HUNGRY_MINUTES = 30      # how long after food before they are hungry again

# our own little song: (who, line, pitch)
SONG = [("Johnson", "Daddy, daddy, look and see,", "+25Hz"), ("Dora", "two small twins, as happy as can be!", "+45Hz"),
        ("Johnson", "I will run and jump so high,", "+35Hz"), ("Dora", "I will paint you a big blue sky.", "+55Hz"),
        ("Johnson", "La la la, we love you so,", "+45Hz"), ("Dora", "hold our hands and never let go!", "+30Hz")]
COMMANDS = r"\b(feed|sing|song|chase|fight|fighting|settle|make up|roam|play around)\b"

TRAITS = {
    "Johnson": {"color": "Blue, like my star shirt!", "like": "Robots, football and space!",
                "dream": "I want to fly a rocket and take Dora with me.", "food": "Jollof rice!",
                "who": "I'm Johnson, the brave twin. I love asking why."},
    "Dora": {"color": "Pink, like my bow!", "like": "Drawing, singing and flowers!",
             "dream": "I want to be a doctor and look after everyone.", "food": "Fried plantain!",
             "who": "I'm Dora, the caring twin. I'm a little bit cheeky too."},
}
TALKS = [
    [("Johnson", "Dora, do you think Daddy is busy?"), ("Dora", "Yes. Let's be good so he's proud.")],
    [("Dora", "Johnson, I drew a picture of us!"), ("Johnson", "Did you make me tall?"), ("Dora", "Taller than the chair!")],
    [("Johnson", "When I fly my rocket, will you come?"), ("Dora", "Only if I can bring flowers.")],
    [("Dora", "Who is the older twin?"), ("Johnson", "Me! By one tiny second."), ("Dora", "Hmph! Says who?")],
]


class Pet(mochi.Johnson):
    def __init__(self, family, name):
        self.family, self.who, self.hidden = family, name, False
        super().__init__()

    # ---------- setup hooks ----------
    def make_window(self):
        return tk.Toplevel(self.family.root)

    def run_loop(self):
        if self.who == "Dora":
            self.voice = mochi.Voice("en-GB-MaisieNeural", "+30Hz", "Dora")
            self.watch = False
            self.next_water = self.next_battery = float("inf")
            self.x -= 220
        self.next_sad = float("inf")
        self.hungry_at = time.time() + HUNGRY_MINUTES * 60
        if self.who == "Dora":
            self.frame = 45          # so the twins don't blink together

    def start_listening(self):
        if self.who == "Johnson":      # one microphone for both
            super().start_listening()

    def toggle_listening(self):
        leader = self.family.pets["Johnson"]
        mochi.Johnson.toggle_listening(leader)

    def picture(self, state, frame, talking):
        gap = self.pointer[0] - (self.x + mochi.W / 2)   # eyes follow the mouse
        look = 0 if abs(gap) < 120 else (1 if gap > 0 else -1)
        return mochi.doll.frame(state, frame, self.perched, talking, (mochi.W, mochi.H), self.who, look)

    def build_menu(self):
        super().build_menu()
        for label, word in (("Feed me", "feed"), ("Feed both", "feed both"), ("Sing for me", "sing"),
                            ("Chase each other", "chase"), ("Fight", "fight"), ("Settle / make up", "settle"),
                            ("Roam around", "roam")):
            self.menu.add_command(label=label, command=lambda w=word: self.family.command(w, [self]))
        self.menu.delete("Goodbye")
        self.menu.add_command(label="Send to another room", command=lambda: self.family.hide(self))
        self.menu.add_command(label="Bring both back", command=self.family.bring_back)
        self.menu.add_command(label="Goodbye (close both)", command=self.family.root.destroy)

    def feed(self):
        self.hungry_at = time.time() + HUNGRY_MINUTES * 60
        self.target = None
        self.ground()
        self.snack()

    # ---------- talking ----------
    def say(self, text, secs=4, force=False, spoken=None):
        if self.who == "Dora":
            text = text.replace("I'm Johnson", "I'm Dora")
            spoken = spoken and spoken.replace("I'm Johnson", "I'm Dora")
        super().say(text, secs, force, spoken)

    def answer(self, message):
        self.family.attend()
        q = re.sub(r"^\W*((hey|hi|hello) )?(johnson|dora)\b[ ,.!?]*", "", message.lower().strip())
        t, text = TRAITS[self.who], None
        if re.search(COMMANDS, q):
            return self.family.command(q, [self])
        if re.search(r"\beat\b|here.*food|breakfast|lunch|dinner", q) and not re.search(r"like|what|favou?rite", q):
            return self.family.command("feed", [self])
        twin = "Dora" if self.who == "Johnson" else "Johnson"
        if not q:
            text = "Yes, Daddy?"
        elif re.search(r"who are you|your name|about you", q):
            text = t["who"]
        elif re.search(r"colou?r", q):
            text = t["color"]
        elif re.search(r"do you like|hobby|favou?rite thing", q):
            text = t["like"]
        elif re.search(r"food|eat", q):
            text = t["food"]
        elif re.search(r"dream|grow up", q):
            text = t["dream"]
        elif "love you" in q:
            text = "I love you too, Daddy!"
        elif re.search(r"twin|sister|brother|" + twin.lower(), q):
            self.family.visit(self)
            text = f"{twin} is my twin and my best friend!"
        if text:
            self.say(text, 5, True)
            return text
        return super().answer(q)

    # ---------- mouse ----------
    def press(self, e):
        self.was_crying = self.state == "cry" and not self.upset
        self.family.attend()
        super().press(e)

    def release(self, e):
        if self.was_crying and not self.dragging:
            self.add_hearts()
            self.do("wave", 4, "Daddy! You came!")
            return
        super().release(e)

    def open_chat(self):
        self.family.open_chat(self)

    def think(self):
        self.last_move = time.time()   # no automatic sleeping
        super().think()

    def hear(self):
        while not self.heard.empty():
            kind, text = self.heard.get()
            if kind == "status":
                self.say(text, 3, True)
            else:
                self.family.heard(text)


class Family:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        now = time.time()
        self.attention, self.next_cry, self.next_talk = now, 0, now + 40
        self.scene, self.next_hungry = 0, 0
        self.fighting = False
        self.apart_since, self.talk_id, self.awake, self.chat = None, 0, (None, 0), None
        self.pets = {}
        for name in ("Johnson", "Dora"):
            self.pets[name] = Pet(self, name)
        self.root.after(1000, self.update)

    def attend(self):
        crying = time.time() - self.attention > NEGLECT_MINUTES * 60
        self.attention, self.talk_id = time.time(), self.talk_id + 1
        self.next_talk = self.attention + 45
        if crying:
            for p in self.pets.values():
                p.do("wave", 4)

    def heard(self, text):
        if any(time.time() < p.text_until for p in self.pets.values()):
            return                      # don't listen to themselves
        text = text.lower().replace("john son", "johnson").replace("door a", "dora")
        called = [n for n in self.pets if re.search(r"\b" + n.lower() + r"\b", text)]
        if not called and re.search(COMMANDS, text):
            self.command(text, list(self.pets.values()))
            return
        if not called:
            name, until = self.awake
            if not (text and name and time.time() < until):
                return
            called = [name]
        for name in called:
            pet = self.pets[name]
            if pet.hidden:
                self.bring_back()
            command = re.sub(r"\b(johnson|dora)\b", "", text).strip() if len(called) > 1 else \
                text.split(name.lower(), 1)[-1].strip()
            pet.answer(command)
        self.awake = (called[0], time.time() + 12)

    # ---------- games between the twins ----------
    def command(self, words, pets):
        self.attend()
        both = list(self.pets.values())
        self.scene += 1                  # ends any song, chase or fight
        scene = self.scene
        for p in both:
            p.target = None
        if "feed" in words:
            eaters = both if re.search("both|them", words) else pets
            for p in eaters:
                p.feed()
            self.fighting = False
            return "Yum! Thank you, Daddy!"
        if any(p.hidden for p in both):
            self.bring_back()
        if re.search("settle|make up|stop", words):
            self.settle(scene)
            return "Okay, Daddy. We'll be friends."
        for p in both:
            p.upset = p.catch = 0
            p.ground()
        self.fighting = False
        if re.search("sing|song", words):
            self.sing(0, scene)
            return "This song is for you, Daddy!"
        if "chase" in words:
            both[1].say("Catch me if you can!", 4, True)
            self.chase(scene, time.time() + 15)
            return "Ready, steady, go!"
        if "fight" in words:
            self.fight(scene)
            return "Hmph!"
        self.roam(both)
        return "Let's explore!"

    def sing(self, i, scene):
        if scene != self.scene:
            return
        if i == len(SONG):
            for p in self.pets.values():
                p.voice.pitch = "+20Hz" if p.who == "Johnson" else "+30Hz"
                p.do("clap", 5)
            return
        name, line, pitch = SONG[i]
        pet = self.pets[name]
        pet.voice.pitch = pitch
        pet.say("♪ " + line, 4, True, spoken=line)
        for p in self.pets.values():
            p.do("dance", 5)
        self.next_talk = time.time() + 60
        self.root.after(4200, lambda: self.sing(i + 1, scene))

    def roam(self, pets):
        for p in pets:
            p.target = (random.randint(p.left, max(p.left, p.right - mochi.W)), float(p.floor - mochi.H))
            p.perched = False
            p.do("walk", 60)

    def chase(self, scene, end):
        if scene != self.scene:
            return
        a, b = self.pets["Johnson"], self.pets["Dora"]
        if time.time() > end:
            a.target = b.target = None
            a.do("dance", 5, "Caught you! That was fun!")
            b.do("clap", 5)
            return
        if not b.target:
            self.roam([b])
        a.target, a.perched = (b.x, b.y), False
        a.do("walk", 2)
        self.root.after(200, lambda: self.chase(scene, end))

    def fight(self, scene):
        self.fighting = True
        lines = random.choice([("That was my crayon!", "No, it's mine!"), ("You pushed me!", "You started it!")])
        for delay, name, line in ((0, "Dora", lines[0]), (4500, "Johnson", lines[1]),
                                  (9000, "Dora", "I'm not talking to you!")):
            self.root.after(delay, lambda n=name, t=line: scene == self.scene and self.pets[n].do("angry", 6, t))
        self.root.after(20000, lambda: self.settle(scene))     # they make up by themselves

    def settle(self, scene):
        if scene != self.scene:
            return
        self.fighting = False
        a, b = self.pets["Johnson"], self.pets["Dora"]
        self.visit(a)
        a.say("I'm sorry, Dora.", 4, True)
        self.root.after(4500, lambda: b.do("wave", 4, "I'm sorry too. Twins forever!"))
        self.root.after(9000, lambda: (a.do("dance", 5), b.do("dance", 5)))

    def check_hunger(self, now, here):
        hungry = [p for p in here if now > p.hungry_at]
        if hungry and now > self.next_hungry and not self.fighting:
            self.next_hungry = now + 40
            p = random.choice(hungry)
            p.do("sad", 8, "Daddy, I'm hungry! Please feed me.")

    def open_chat(self, pet):
        self.attend()
        if self.chat and self.chat.winfo_exists():
            self.chat.destroy()
        win = self.chat = tk.Toplevel(self.root)
        win.title("Chat with " + pet.who)
        win.attributes("-topmost", True)
        log = tk.Text(win, width=44, height=16, wrap="word", state="disabled", font=("Segoe UI", 10))
        log.pack(fill="both", expand=True)
        entry = tk.Entry(win, font=("Segoe UI", 11))
        entry.pack(fill="x", ipady=5)

        def send(event):
            msg = entry.get().strip()
            if not msg:
                return
            entry.delete(0, "end")
            target = pet
            for name, other in self.pets.items():
                if msg.lower().startswith(name.lower()):
                    target = other
            log.config(state="normal")
            log.insert("end", f"Daddy: {msg}\n{target.who}: {target.answer(msg)}\n\n")
            log.config(state="disabled")
            log.see("end")

        entry.bind("<Return>", send)
        entry.focus_force()

    def twin(self, pet):
        return self.pets["Dora" if pet.who == "Johnson" else "Johnson"]

    def visit(self, pet):
        other = self.twin(pet)
        if other.hidden:
            return
        side = -200 if pet.x < other.x else 200
        x = min(max(other.x + side, pet.left), pet.right - mochi.W)
        pet.target, pet.perched = (x, other.y), False
        pet.do("walk", 60)

    def hide(self, pet):
        if self.twin(pet).hidden:
            return
        pet.hidden = True
        pet.root.withdraw()
        self.next_cry = 0

    def bring_back(self):
        for p in self.pets.values():
            if p.hidden:
                p.hidden = False
                p.root.deiconify()
                p.root.attributes("-topmost", True)
                p.do("wave", 4, "I'm back!")
                self.twin(p).do("dance", 5, "Yay! My twin is back!")

    def cry(self, pet, line):
        pet.target = None
        pet.do("cry", 12, line)

    def update(self):
        now = time.time()
        a, b = self.pets["Johnson"], self.pets["Dora"]
        here = [p for p in (a, b) if not p.hidden]
        busy = any(p.state in ("drag", "fall", "sleep") or p.phase or p.upset or p.catch for p in here)
        if len(here) == 1:              # one cries without the other
            if now > self.next_cry and not busy:
                self.next_cry = now + 14
                self.cry(here[0], f"I want {self.twin(here[0]).who}! I can't be without my twin!")
        elif busy:
            pass
        elif now - self.attention > NEGLECT_MINUTES * 60:
            if now > self.next_cry:
                self.next_cry = now + 14
                self.cry(a, "Daddy! Where are you? Waaah!")
                self.root.after(5000, lambda: self.still_neglected() and self.cry(b, "Daddy, please look at us!"))
        elif abs(a.x - b.x) > 650 or abs(a.y - b.y) > 400:
            self.apart_since = self.apart_since or now
            if now - self.apart_since > 45:
                self.apart_since = None
                a.say("I miss Dora. I'm coming!", 4)
                self.visit(a)
        elif now > self.next_talk and all(now > p.text_until and not p.target for p in here):
            self.next_talk = now + random.randint(60, 120)
            self.scene += 1
            what = random.choice(["talk", "talk", "roam", "chase", "fight"])
            if what == "talk":
                self.converse(random.choice(TALKS), self.talk_id)
            elif what == "roam":
                self.roam(here)
            elif what == "chase":
                self.chase(self.scene, now + 12)
            else:
                self.fight(self.scene)
        if not busy:
            self.check_hunger(now, here)
        self.root.after(1000, self.update)

    def still_neglected(self):
        return time.time() - self.attention > NEGLECT_MINUTES * 60

    def converse(self, lines, talk_id):
        if not lines or talk_id != self.talk_id:
            return
        name, line = lines[0]
        pet = self.pets[name]
        if not pet.hidden:
            pet.do("wave", 4, line)
            self.root.after(5000, lambda: self.converse(lines[1:], talk_id))


def main():
    Family().root.mainloop()
