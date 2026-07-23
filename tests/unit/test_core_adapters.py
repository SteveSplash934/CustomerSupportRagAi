import pytest
from src.core.ports.inference_port import AbstractInferenceProvider
from src.core.ports.storage_port import AbstractStorageProvider
from src.core.adapters.openrouter_adapter import OpenRouterAdapter
from src.core.adapters.cloudflare_r2_adapter import CloudflareR2Adapter


def test_openrouter_adapter_implements_inference_port():
    adapter = OpenRouterAdapter()
    assert isinstance(adapter, AbstractInferenceProvider)


def test_cloudflare_r2_adapter_implements_storage_port():
    adapter = CloudflareR2Adapter()
    assert isinstance(adapter, AbstractStorageProvider)