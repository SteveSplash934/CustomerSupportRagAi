import pytest
from src.core.ports.inference_port import AbstractInferenceProvider
from src.core.ports.storage_port import AbstractStorageProvider
from src.core.adapters.openrouter_adapter import OpenRouterAdapter
from src.core.adapters.minio_adapter import MinIOAdapter


def test_openrouter_adapter_implements_inference_port():
    adapter = OpenRouterAdapter()
    assert isinstance(adapter, AbstractInferenceProvider)


def test_minio_adapter_implements_storage_port():
    adapter = MinIOAdapter()
    assert isinstance(adapter, AbstractStorageProvider)