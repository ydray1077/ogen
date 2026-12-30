"""Names the records do not hold (nicknames, parents, therapists), found in staff's free text before it goes to the
cloud model. GolemPII-v2-small, an open Hebrew model that only marks personal details, runs inside this process:
about 260 MB of memory and 15 ms a text on two cores. The text never leaves the machine to be checked.

The model file is not in git: get_names_model.py downloads it, scripts/build_names_model.py made it."""
import json
import re
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

MODEL = Path(__file__).with_name("names_model")
WORD = re.compile(r"[א-ת]+(?:['׳\"״-][א-ת]+)*['׳]?|[A-Za-z]+(?:['-][A-Za-z]+)*")
WINDOW, OVERLAP = 512, 64      # tokens; a longer text is read in overlapping windows, so nothing is cut off unread
# Never replaced, whatever the model says: hiding one of these would hide a danger from the assessment.
DANGER = re.compile(r"[והשבלכמ]{0,3}(?:סכין|אולר|אקדח|רובה|נשק|כדורים|תרופות|סם|סמים|אלכוהול|חבל|דם|מוות|ריב|מכות)")


class NameFinder:
    def __init__(self, folder: Path = MODEL):
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(WINDOW, stride=OVERLAP)
        labels = json.loads((folder / "config.json").read_text(encoding="utf-8"))["id2label"]
        self.labels = [labels[str(i)] for i in range(len(labels))]
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.enable_cpu_mem_arena = False      # give memory back between texts: the server is small
        self.session = ort.InferenceSession(str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"])

    def find(self, texts: list[str]) -> list[str]:
        """Every name in any of the texts, as written there (a prefix letter may still be attached: "שקווין")."""
        return list(dict.fromkeys(n for t in texts for n in names_in(t, self._labelled(t))
                                  if not DANGER.fullmatch(n)))

    def _labelled(self, text: str) -> list[tuple[int, int, str]]:
        """(start, end, label) for each token the model marked as part of a first or last name."""
        first = self.tokenizer.encode(text)
        out = []
        for part in [first, *first.overflowing]:
            ids = np.array([part.ids])
            scores = self.session.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0][0]
            for (start, end), best in zip(part.offsets, scores.argmax(-1)):
                if start < end and self.labels[best].endswith("_NAME"):
                    out.append((start, end, self.labels[best]))
        return out


def names_in(text: str, labelled: list[tuple[int, int, str]]) -> list[str]:
    """Whole words the labels touch. A surname joins the word before it ("רחל כהן"), so a parent is not taken for the
    student whose surname they share. Anything else starts a new name: "דני ורוני" are two people."""
    out: list[str] = []
    end = None
    for w in WORD.finditer(text):
        label = next((name for a, b, name in labelled if a < w.end() and b > w.start()), None)
        if label is None:
            continue
        surname = label.endswith("LAST_NAME") and not w.group().startswith("ו")      # "and", far more often than a surname
        if out and surname and text[end:w.start()] == " ":
            out[-1] += " " + w.group()
        else:
            out.append(w.group())
        end = w.end()
    return out
