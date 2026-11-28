"""Is the customer upset?  Emotion model + support-specific frustration cues.

Two signals, either can flag a message:
  1. Emotion model: SamLowe/roberta-base-go_emotions (ONNX, quantized), trained
     on 58k human-labelled comments with 28 emotions. Upset score = the highest
     of anger, annoyance, disappointment and disapproval.
  2. Frustration cues the emotion model misses in support messages: demands
     ("do something", "sort it out"), repeat contact ("third time", "nobody
     answers"), long waits ("still waiting", "two weeks"), failed deliveries
     ("never received", "marked as delivered"), threats to leave, swearing,
     "!!!" and shouting in capitals.

A plain sentiment model was tried and rejected: it rates ordinary problem
reports ("I forgot my password") as more negative than angry ones.
Threshold and cue list were checked against 300 hand-labelled real tweets
(data/twitter_eval_tone_labels.json); see scripts/eval_tone.py.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field

import numpy as np

EMOTION_REPO = "SamLowe/roberta-base-go_emotions-onnx"
UPSET_EMOTIONS = ("anger", "annoyance", "disappointment", "disapproval")
UPSET_THRESHOLD = float(os.environ.get("UPSET_THRESHOLD", "0.15"))
FEELING = {"anger": "angry", "annoyance": "annoyed", "disappointment": "disappointed",
           "disapproval": "unhappy"}

# (plain-language name, pattern). Matched case-insensitively.
CUES = [
    ("demands action", r"\b(do something|sort (it|this) out|fix (it|this)|deal with (it|this)|"
                       r"get (it|this|your \w+) together|i demand|asap|right now|immediately)\b"),
    ("has contacted before", r"\b(again|once again|(second|third|fourth|fifth|\d+(st|nd|rd|th)) time|"
                             r"how many times|keep (getting|being|having)|every time|nobody|no one|"
                             r"no response|no reply|not responding|ignor(ed|ing)|on hold)\b"),
    ("has been waiting", r"\b(still (waiting|not|haven'?t|hasn'?t|no)|been waiting|"
                         r"(\d+|two|three|four|five|six|several|many) (days|weeks|months)|for (days|weeks|months))\b"),
    ("order never arrived", r"\b(never (received|arrived|came|got|showed up|delivered)|"
                            r"marked as delivered|says (it was )?delivered|not (been )?delivered|"
                            r"(lost|missing|stolen) (my )?(package|parcel|order|item))\b"),
    ("threatens to leave", r"\b(never again|take my business|lost a customer|"
                           r"close my account|done with you|last time i)\b"),
    ("strong words", r"\b(worst|terrible|horrible|awful|useless|pathetic|disgusting|unacceptable|"
                     r"ridiculous|joke|scam|fraud|rip ?off|sucks|hate|furious|angry|fed up|"
                     r"disappointed|frustrat\w*|wtf|fuck\w*|shit\w*|crap|damn)\b"),
]
_CUES = [(name, re.compile(p, re.I)) for name, p in CUES]
_CAPS_WORD = re.compile(r"\b[A-Z]{3,}\b")
_NOISE = re.compile(r"@\w+|https?://\S+")


@dataclass
class Tone:
    upset: bool
    score: float                         # emotion model upset score, 0..1
    emotion: str                         # strongest upset emotion
    cues: list[str] = field(default_factory=list)


def frustration_cues(text: str) -> list[str]:
    found = [name for name, rx in _CUES if rx.search(text)]
    if "!!" in text:
        found.append("several exclamation marks")
    plain = _NOISE.sub(" ", text)
    words = re.findall(r"[A-Za-z]+", plain)
    caps = _CAPS_WORD.findall(plain)
    if len(words) >= 4 and len(caps) >= 2 and len(caps) / len(words) >= 0.25:
        found.append("shouting in capitals")
    return found


def for_model(text: str) -> str:
    """Text as the emotion model should see it: no @handles or links, and shouted
    words lowercased. The model was trained on normal text and reads capitals
    poorly: "this is RIDICULOUS" scores 8% upset, "this is ridiculous" 29%.
    (Shouting itself is still caught by frustration_cues, which sees the original.)"""
    return _CAPS_WORD.sub(lambda m: m.group(0).lower(), _NOISE.sub(" ", text))


class EmotionModel:
    def __init__(self, repo: str = EMOTION_REPO):
        os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
        import onnxruntime as ort
        from tokenizers import Tokenizer

        from .embeddings import hub_file

        cfg = json.load(open(hub_file(repo, "config.json"), encoding="utf-8"))
        labels = [cfg["id2label"][str(i)] for i in range(len(cfg["id2label"]))]
        self.cols = [labels.index(e) for e in UPSET_EMOTIONS]
        self.tokenizer = Tokenizer.from_file(hub_file(repo, "tokenizer.json"))
        self.tokenizer.enable_truncation(128)
        self.tokenizer.enable_padding(pad_id=1, pad_token="<pad>")
        self.session = ort.InferenceSession(hub_file(repo, "onnx/model_quantized.onnx"),
                                            providers=["CPUExecutionProvider"])

    def upset_scores(self, texts: list[str], batch_size: int = 64) -> np.ndarray:
        """(n, 4) sigmoid scores for anger, annoyance, disappointment, disapproval."""
        out = []
        for i in range(0, len(texts), batch_size):
            enc = self.tokenizer.encode_batch([for_model(t) for t in texts[i:i + batch_size]])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            logits = self.session.run(None, {"input_ids": ids, "attention_mask": mask})[0]
            out.append(1 / (1 + np.exp(-logits[:, self.cols])))
        return np.vstack(out)

    def tone(self, text: str, threshold: float = UPSET_THRESHOLD) -> Tone:
        s = self.upset_scores([text])[0]
        cues = frustration_cues(text)
        score = float(s.max())
        return Tone(upset=score >= threshold or bool(cues), score=score,
                    emotion=UPSET_EMOTIONS[int(s.argmax())], cues=cues)


def get_tone(model: EmotionModel | None, text: str) -> Tone:
    """Tone of a message. Without an emotion model loaded, frustration cues only."""
    if model is None:
        cues = frustration_cues(text)
        return Tone(upset=bool(cues), score=0.0, emotion="annoyance", cues=cues)
    return model.tone(text)
