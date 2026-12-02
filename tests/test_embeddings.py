"""
Kiểm thử EMBEDDINGS_PROVIDER: client API giả lập, không cần mạng, torch hay FAISS.
"""

import json
import sys
import types
import math
from types import SimpleNamespace

import pytest

from app.core import config
from app.rag import embeddings
from app.rag.embeddings import (
    INDEX_INFO_FILE,
    IndexMismatchError,
    OpenAICompatibleEmbeddings,
    check_index_info,
    create_embedding_model,
    write_index_info,
)


class FakeEmbeddingsAPI:
    """Giả lập client.embeddings.create: vector = [độ dài text, 0, 0], trả về lộn thứ tự."""

    def __init__(self):
        self.calls = []
        self.embeddings = self

    def create(self, model, input):
        self.calls.append((model, list(input)))
        data = [SimpleNamespace(index=i, embedding=[float(len(t)), 0.0, 0.0]) for i, t in enumerate(input)]
        return SimpleNamespace(data=list(reversed(data)))


def test_openai_compatible_embeddings_batches_and_normalizes():
    api = FakeEmbeddingsAPI()
    model = OpenAICompatibleEmbeddings(model="text-embedding-3-small", base_url="x", batch_size=2, client=api)

    vectors = model.embed_documents(["a", "bb", "ccc"])

    assert [len(batch) for _, batch in api.calls] == [2, 1]
    assert all(name == "text-embedding-3-small" for name, _ in api.calls)
    assert vectors == [[1.0, 0.0, 0.0]] * 3  # đúng thứ tự và đã chuẩn hoá về độ dài 1
    assert math.isclose(sum(x * x for x in model.embed_query("xin chào")), 1.0)


def test_zero_vector_is_not_divided_by_zero():
    assert OpenAICompatibleEmbeddings._normalize([0.0, 0.0]) == [0.0, 0.0]


def test_provider_selects_api_embeddings(monkeypatch):
    # Module `openai` giả để CI không cần cài SDK
    fake_openai = types.ModuleType("openai")
    fake_openai.OpenAI = lambda **kwargs: SimpleNamespace(kwargs=kwargs)
    monkeypatch.setitem(sys.modules, "openai", fake_openai)
    monkeypatch.setattr(config, "EMBEDDINGS_PROVIDER", "openai_compatible")
    monkeypatch.setattr(config, "EMBEDDINGS_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setattr(config, "EMBEDDINGS_MODEL", "nomic-embed-text")
    monkeypatch.setattr(config, "EMBEDDINGS_BATCH_SIZE", 16)

    model = create_embedding_model()

    assert isinstance(model, OpenAICompatibleEmbeddings)
    assert model.model == "nomic-embed-text" and model.batch_size == 16
    # Không có key (Ollama) thì vẫn truyền giá trị khác rỗng cho SDK
    assert model._client.kwargs["base_url"] == "http://localhost:11434/v1"
    assert model._client.kwargs["api_key"] == "not-needed"


@pytest.fixture
def hf_config(monkeypatch):
    monkeypatch.setattr(config, "EMBEDDINGS_PROVIDER", "huggingface")
    monkeypatch.setattr(config, "EMBEDDINGS_MODEL", "model-a")


def test_index_info_roundtrip_passes(tmp_path, hf_config):
    write_index_info(str(tmp_path), dimension=384)

    info = json.loads((tmp_path / INDEX_INFO_FILE).read_text(encoding="utf-8"))
    assert info == {"provider": "huggingface", "model": "model-a", "dimension": 384}
    check_index_info(str(tmp_path))  # cùng cấu hình: không lỗi


def test_index_built_with_other_model_is_rejected(tmp_path, hf_config, monkeypatch):
    write_index_info(str(tmp_path), dimension=384)
    monkeypatch.setattr(config, "EMBEDDINGS_PROVIDER", "openai_compatible")
    monkeypatch.setattr(config, "EMBEDDINGS_MODEL", "text-embedding-3-small")

    with pytest.raises(IndexMismatchError, match="build_vector_db.py"):
        check_index_info(str(tmp_path))


def test_old_index_without_info_only_warns(tmp_path, hf_config):
    check_index_info(str(tmp_path))  # index cũ chưa có embeddings.json: không chặn


def test_get_embedding_model_is_cached(monkeypatch):
    created = []
    monkeypatch.setattr(embeddings, "_embedding_model", None)
    monkeypatch.setattr(embeddings, "create_embedding_model", lambda: created.append(1) or object())

    assert embeddings.get_embedding_model() is embeddings.get_embedding_model()
    assert len(created) == 1
