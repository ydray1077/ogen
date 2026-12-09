import hashlib

DIM = 1024
# Words that pull a text toward a fixed set of dimensions, so similar topics land near each other.
TOPICS = {"אובדנות": 0, "אובדני": 0, "למות": 0, "פסיכולוג": 0, "אלימות": 1, "אירוע": 1, "הורים": 2}


class FakeEmbedder:
    def __init__(self):
        self.calls = []

    def embed(self, texts, kind):
        self.calls.append((kind, len(texts)))
        out = []
        for t in texts:
            v = [0.0] * DIM
            for word, topic in TOPICS.items():
                if word in t:
                    for d in range(topic * 10, topic * 10 + 10):
                        v[d] += 1.0
            h = int(hashlib.sha256(t.encode()).hexdigest(), 16)
            v[500 + h % 400] += 0.05  # small unique component, never zero vector
            out.append(v)
        return out


class FakeTagger:
    RULES = {"אובדנות": "self_harm_concern", "אלימות": "violence"}

    def tags(self, text, title):
        found = sorted({tag for word, tag in self.RULES.items() if word in text or word in title})
        return found or ["general"]
