"""Ask a local Ollama model to design a cut-paper scene, then paint it locally."""

import json
import re
from functools import lru_cache
from urllib.error import URLError
from urllib.request import Request, urlopen

from .motifs import COLORS, MOTIFS, compose

CHOICES = {
    "subject": list(MOTIFS),
    "placement": ["left", "center", "right"],
    "depth": ["far", "middle", "near"],
    "color": list(COLORS),
}
LAYER = {
    "type": "object",
    "additionalProperties": False,
    "required": list(CHOICES),
    "properties": {
        key: {"type": "string", "enum": values} for key, values in CHOICES.items()
    },
}
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["layers"],
    "properties": {
        "layers": {"type": "array", "minItems": 1, "maxItems": 3, "items": LAYER}
    },
}


def request(route, payload, timeout):
    try:
        req = Request(
            "http://127.0.0.1:11434/api/" + route,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(req, timeout=timeout) as response:
            return json.load(response)
    except (OSError, URLError) as exc:
        raise ValueError(
            "The local Ollama illustrator is unavailable. Start Ollama and install the chosen model, or leave the model field blank."
        ) from exc


@lru_cache(maxsize=4)
def local_model(name):
    if "cloud" in name.lower() or not re.fullmatch(r"[\w./:-]{1,100}", name):
        raise ValueError("Choose a locally installed Ollama GGUF model.")
    info = request("show", {"model": name}, 15)
    if (
        info.get("remote_model")
        or info.get("remote_host")
        or info.get("details", {}).get("format") != "gguf"
    ):
        raise ValueError("The model must be installed locally in GGUF format.")
    return name


def model_plate(text, size, direction, model):
    prompt = (
        "Design one editorial cut-paper illustration. Select between one and three distinct matching subjects. "
        "Place the most important subject near the center and secondary subjects further away. Match requested colors. "
        "Use only the supplied JSON schema.\nScene: "
        + text
        + "\nDirection: "
        + direction
    )
    answer = request(
        "generate",
        {
            "model": local_model(model),
            "prompt": prompt,
            "stream": False,
            "format": SCHEMA,
            "options": {"temperature": 0, "num_predict": 550},
        },
        150,
    )
    try:
        layers = json.loads(answer["response"])["layers"]
        if not isinstance(layers, list) or not 1 <= len(layers) <= 3:
            raise ValueError()
        if not all(
            isinstance(layer, dict)
            and all(layer.get(k) in opts for k, opts in CHOICES.items())
            for layer in layers
        ):
            raise ValueError()
        return compose(text, size, direction, layers)
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError(
            "The local illustrator returned an incomplete scene. Retry or use the built-in illustrator."
        ) from exc
