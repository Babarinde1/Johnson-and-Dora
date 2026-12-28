"""Johnson's rule-based brain: no AI service, no API key."""
import random
import re
import time

JOKES = ["Why do programmers like dark mode? Because light attracts bugs!",
         "I told my computer I needed a break. It froze.",
         "Why did the baby bring a ladder? To reach high school!"]


def has(text, *words):
    return any(re.search(r"\b" + w + r"\b", text) for w in words)


def reply(message):
    """Return (answer, action, data)."""
    q = message.lower().replace("’", "'").strip()
    q = re.sub(r"\bjohn son\b", "johnson", q)
    q = re.sub(r"^((hey|hi|hello|ok|okay) )?johnson\b[ ,.!?]*", "", q)
    if not q:
        return "Yes? I'm here!", None, None
    where = [w for w in ("left", "right", "up", "down", "top", "bottom", "middle", "center", "centre", "here")
             if has(q, w)]
    only = re.fullmatch(r"((to the |the )?(left|right|up|down|top|bottom|middle|center|centre)[ .!]*)+", q)
    if where and (only or has(q, "move", "go", "walk", "run", "come", "fly")) and not has(q, "don't", "dont", "stop"):
        far = has(q, "all the way", "corner", "top", "bottom", "edge")
        return "Okay, coming!" if "here" in where else "Okay, moving!", "move", (where, bool(far))
    m = re.search(r"remind me in (\d{1,4}) ?(?:minutes?|mins?) (?:to |about )?(.+)", q)
    if m and 1 <= int(m[1]) <= 1440:
        return f"Okay! I'll remind you in {m[1]} minutes.", "remind", (int(m[1]), m[2])
    if has(q, "sorry"):
        return "", "sorry", None
    if has(q, "don't", "dont", "stop"):
        return "Okay, I'll stop.", "stop", None
    if has(q, "how are you"):
        return "I'm super happy! How are you?", None, None
    if has(q, "your name", "who are you"):
        return "I'm Johnson, your little desktop buddy!", None, None
    for words, action, answer in (
            (("clap", "applause"), "clap", "Clap clap! Yay!"),
            (("dance",), "dance", "Dance party!"),
            (("jump", "hop"), "jump", "Boing! Watch me!"),
            (("wave",), "wave", "Hi hi!"),
            (("walk",), "walk", "Off I go!"),
            (("sit", "sit down"), "sit", "Okay, sitting!"),
            (("sleep", "good night", "bedtime", "nap"), "sleep", "Nighty night!"),
            (("wake up", "get up", "stand up"), "up", "I'm up!")):
        if has(q, *words):
            return answer, action, None
    if has(q, "time"):
        return time.strftime("It's %I:%M %p."), None, None
    if has(q, "date", "day is it", "today's date"):
        return time.strftime("Today is %A, %d %B %Y."), None, None
    if has(q, "joke", "funny"):
        return random.choice(JOKES), None, None
    if has(q, "sad", "upset", "tired", "lonely", "bad day", "not good", "not happy"):
        return "Aww, I'm sorry. Do you want to tell me about it?", None, None
    if has(q, "happy", "great", "awesome", "good news", "i did it"):
        return "Yay! I'm clapping for you!", "clap", None
    if has(q, "hello", "hi", "hey", "good morning", "good evening"):
        return "Hiii! What shall we do today?", None, None
    if has(q, "thank", "thanks"):
        return "You're welcome!", None, None
    if has(q, "play", "game", "bored"):
        return "Let's play! Right-click me and open Games.", None, None
    if has(q, "help", "what can you do"):
        return ("Try: dance, clap, jump, sit, sleep, walk, joke, time, "
                "or 'remind me in 10 minutes to drink water'."), None, None
    return "I don't know that one yet. Type 'help' to see what I understand.", None, None
