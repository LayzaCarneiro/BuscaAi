"""Pinned E5 cache and isolated cold-start bootstrap."""

from __future__ import annotations

import gc
import importlib.util
import ipaddress
import os
import sys
import weakref
from pathlib import Path
from typing import Any

REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"


def bootstrap(packages: str) -> None:
    root = Path(__file__).resolve().parents[2]
    src = root / "src"
    sys.path[:0] = [str(src), str(root)]
    sys.path.append(packages)
    os.environ.update(HF_HUB_OFFLINE="1", PYTHON_DOTENV_DISABLED="1")

    def guard(event: str, args: tuple[Any, ...]) -> None:
        if event in {"socket.connect", "socket.sendto", "socket.sendmsg"}:
            address = args[1]
            if not isinstance(address, tuple):
                return
            host = address[0]
        elif event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex"}:
            host = args[0]
            if host is None:
                return
        else:
            return
        if host in ("localhost", b"localhost"):
            return
        try:
            if ipaddress.ip_address(host).is_loopback:
                return
        except ValueError:
            pass
        raise PermissionError("Acesso externo bloqueado")

    sys.addaudithook(guard)
    for name in ("buscai", "userintent"):
        spec = importlib.util.find_spec(name)
        assert spec and spec.origin and Path(spec.origin).resolve().is_relative_to(src)
        assert not any((Path(p) / name).exists() and Path(p).resolve() != src for p in sys.path)
        print(name, spec.origin, flush=True)


def snapshot() -> Path:
    from huggingface_hub import snapshot_download

    from buscai.semantic import RECOMMENDED_MODEL_NAME

    files = [
        "1_Pooling/config.json",
        "config.json",
        "model.safetensors",
        "modules.json",
        "sentencepiece.bpe.model",
        "sentence_bert_config.json",
        "special_tokens_map.json",
        "tokenizer.json",
        "tokenizer_config.json",
    ]
    path = Path(
        snapshot_download(RECOMMENDED_MODEL_NAME, revision=REVISION, allow_patterns=files, local_files_only=True)
    )
    assert path.name == REVISION
    for filename in files:
        assert (path / filename).is_file(), filename
    return path


def load_cached(model_name: str, device: str) -> Any:
    from sentence_transformers import SentenceTransformer

    from buscai.semantic import RECOMMENDED_MODEL_NAME

    assert model_name == RECOMMENDED_MODEL_NAME
    return SentenceTransformer(str(snapshot()), device=device, local_files_only=True)


def release(provider: Any) -> None:
    if provider.is_loaded():
        ref = weakref.ref(provider.ensure_loaded())
        provider.unload()
        gc.collect()
        assert not provider.is_loaded()
        assert ref() is None
