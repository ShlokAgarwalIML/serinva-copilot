"""Reads the boss's questions and answers aloud with the neural voice used in the demo video. Only sentences this server wrote are ever spoken,
and only when someone presses Read aloud: the sentence goes to Microsoft's speech service, which needs no key."""
import asyncio
import re
from functools import lru_cache

VOICE, RATE = "en-US-AndrewNeural", "-3%"


def rupees(m):
    """₹1,49,750 as a person says it: 1 lakh 49 thousand 750 rupees."""
    n, out = int(m[1].replace(",", "")), []
    for size, word in ((10_000_000, " crore"), (100_000, " lakh"), (1000, " thousand"), (1, "")):
        if n >= size:
            out.append(f"{n // size}{word}"); n %= size
    return " ".join(out or ["0"]) + " rupees"


def spoken(t):
    t = re.sub(r"₹([\d.]+ (?:lakh|crore))", r"\1 rupees", t)
    t = re.sub(r"₹(\d[\d,]*)", rupees, t)
    t = re.sub(r"\bC(\d\d)(\d\d)\b", r"creator \1 \2", t)
    return t.replace("ASCI", "A.S.C.I.").replace("%", " percent")


@lru_cache(64)
def mp3(text):
    """Raises OSError when the speech service cannot be reached."""
    import edge_tts

    async def run():
        return b"".join([c["data"] async for c in edge_tts.Communicate(spoken(text), VOICE, rate=RATE).stream() if c["type"] == "audio"])
    for last in (False, True):
        try:
            return asyncio.run(asyncio.wait_for(run(), 8))
        except Exception as e:          # the free service drops a connection now and then
            if last:
                raise OSError("voice") from e
