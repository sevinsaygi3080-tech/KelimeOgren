"""Offline English-to-Turkish translation with a local CTranslate2 OPUS-MT model."""

import json
import os


class OfflineTranslator:
    """Loads a CTranslate2 OPUS-MT model and translates English text to Turkish."""

    REQUIRED_FILES = (
        "model.bin",
        "config.json",
        "shared_vocabulary.json",
        "source.spm",
        "target.spm",
    )

    def __init__(self, model_path=None):
        if model_path is None:
            model_path = os.environ.get("KELIMEOGREN_OFFLINE_MODEL")
        if not model_path:
            raise RuntimeError(
                "Offline model path is not set. "
                "Set KELIMEOGREN_OFFLINE_MODEL to the model directory."
            )
        model_path = os.fspath(model_path)
        if not os.path.isdir(model_path):
            raise FileNotFoundError(f"Offline model directory not found: {model_path}")

        missing = [
            name
            for name in self.REQUIRED_FILES
            if not os.path.isfile(os.path.join(model_path, name))
        ]
        if missing:
            raise FileNotFoundError(
                f"Offline model files missing: {', '.join(missing)}"
            )

        self.model_path = model_path
        self.translator = None
        self.source_spm = None
        self.target_spm = None
        self.eos_token = "</s>"
        self.auto_add_source_eos = False
        self._load()

    def _load(self):
        import ctranslate2
        import sentencepiece as sp

        with open(
            os.path.join(self.model_path, "config.json"), encoding="utf-8"
        ) as config_file:
            config = json.load(config_file)
        self.eos_token = config.get("eos_token", "</s>")
        self.auto_add_source_eos = bool(config.get("add_source_eos", False))

        self.translator = ctranslate2.Translator(
            self.model_path, device="cpu", compute_type="int8"
        )
        self.source_spm = sp.SentencePieceProcessor()
        self.source_spm.load(os.path.join(self.model_path, "source.spm"))
        self.target_spm = sp.SentencePieceProcessor()
        self.target_spm.load(os.path.join(self.model_path, "target.spm"))

    def encode(self, text):
        if not text:
            return []
        text = text.strip()
        if not text:
            return []
        tokens = self.source_spm.encode(text, out_type=str)
        if self.eos_token and not self.auto_add_source_eos:
            tokens.append(self.eos_token)
        return tokens

    def decode(self, tokens):
        return self.target_spm.decode(tokens)

    def translate(self, text):
        tokens = self.encode(text)
        if not tokens:
            raise ValueError("Translation input is empty.")
        results = self.translator.translate_batch([tokens])
        if not results or not results[0].hypotheses:
            raise RuntimeError("Offline translation returned no result.")
        output_tokens = results[0].hypotheses[0]
        return self.decode(output_tokens)

    def translate_batch(self, texts):
        return [self.translate(text) for text in texts]
