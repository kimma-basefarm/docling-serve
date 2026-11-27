"""Tests for the RQ S3 staging storage backend settings in docling-serve."""

import pytest

from docling_serve.settings import AsyncEngine, DoclingServeSettings


def _rq_settings(**kwargs) -> DoclingServeSettings:
    return DoclingServeSettings(eng_kind=AsyncEngine.RQ, **kwargs)


def test_default_storage_backend_is_redis():
    settings = _rq_settings(eng_rq_redis_url="redis://localhost:6379/")

    assert settings.eng_rq_storage_backend == "redis"


def test_s3_backend_requires_redis_url_and_bucket():
    # Bucket missing → validation error.
    with pytest.raises(ValueError, match="STAGING_S3_BUCKET"):
        _rq_settings(
            eng_rq_redis_url="redis://localhost:6379/",
            eng_rq_storage_backend="s3",
        )


def test_s3_backend_with_bucket_is_valid():
    settings = _rq_settings(
        eng_rq_redis_url="redis://localhost:6379/",
        eng_rq_storage_backend="s3",
        eng_rq_staging_s3_bucket="staging-bucket",
    )

    assert settings.eng_rq_storage_backend == "s3"
    assert settings.eng_rq_staging_s3_bucket == "staging-bucket"
    assert settings.eng_rq_staging_s3_key_prefix == "docling-staging/"
    assert settings.eng_rq_staging_s3_max_age_hours == 36.0
    assert settings.eng_rq_staging_s3_ttl_hours == 48.0


def test_s3_backend_rejects_partial_credentials():
    with pytest.raises(ValueError, match="provided together"):
        _rq_settings(
            eng_rq_redis_url="redis://localhost:6379/",
            eng_rq_storage_backend="s3",
            eng_rq_staging_s3_bucket="staging-bucket",
            eng_rq_staging_s3_access_key="key-only",
        )


def test_s3_backend_accepts_full_credentials():
    settings = _rq_settings(
        eng_rq_redis_url="redis://localhost:6379/",
        eng_rq_storage_backend="s3",
        eng_rq_staging_s3_bucket="staging-bucket",
        eng_rq_staging_s3_access_key="key",
        eng_rq_staging_s3_secret_key="secret",
    )

    assert settings.eng_rq_staging_s3_access_key == "key"
    assert settings.eng_rq_staging_s3_secret_key == "secret"


def test_s3_backend_settings_loaded_from_env(monkeypatch):
    monkeypatch.setenv("DOCLING_SERVE_ENG_RQ_STORAGE_BACKEND", "s3")
    monkeypatch.setenv("DOCLING_SERVE_ENG_RQ_STAGING_S3_BUCKET", "env-bucket")
    monkeypatch.setenv("DOCLING_SERVE_ENG_RQ_STAGING_S3_ENDPOINT", "minio:9000")
    monkeypatch.setenv("DOCLING_SERVE_ENG_RQ_STAGING_S3_VERIFY_SSL", "false")
    monkeypatch.setenv("DOCLING_SERVE_ENG_RQ_STAGING_S3_KEY_PREFIX", "incoming/")

    settings = _rq_settings(eng_rq_redis_url="redis://localhost:6379/")

    assert settings.eng_rq_storage_backend == "s3"
    assert settings.eng_rq_staging_s3_bucket == "env-bucket"
    assert settings.eng_rq_staging_s3_endpoint == "minio:9000"
    assert settings.eng_rq_staging_s3_verify_ssl is False
    assert settings.eng_rq_staging_s3_key_prefix == "incoming/"


def test_rq_config_wires_staging_settings(monkeypatch):
    from docling_serve import orchestrator_factory

    monkeypatch.setattr(
        orchestrator_factory.docling_serve_settings, "eng_rq_storage_backend", "s3"
    )
    monkeypatch.setattr(
        orchestrator_factory.docling_serve_settings,
        "eng_rq_staging_s3_bucket",
        "staging-bucket",
    )
    monkeypatch.setattr(
        orchestrator_factory.docling_serve_settings,
        "eng_rq_staging_s3_endpoint",
        "minio:9000",
    )
    monkeypatch.setattr(
        orchestrator_factory.docling_serve_settings,
        "eng_rq_staging_s3_access_key",
        "key",
    )
    monkeypatch.setattr(
        orchestrator_factory.docling_serve_settings,
        "eng_rq_staging_s3_secret_key",
        "secret",
    )

    config = orchestrator_factory._build_rq_config()

    assert config.storage_backend == "s3"
    coords = config.staging_s3_coords
    assert coords is not None
    assert coords.bucket == "staging-bucket"
    assert coords.endpoint == "minio:9000"
    assert coords.access_key == "key"
    assert coords.secret_key == "secret"
    assert coords.key_prefix == "docling-staging/"
    assert config.staging_max_age_hours == 36.0
    assert config.staging_ttl_hours == 48.0


def test_rq_config_defaults_to_redis_backend():
    from docling_serve import orchestrator_factory

    config = orchestrator_factory._build_rq_config()

    assert config.storage_backend == "redis"
    assert config.staging_s3_coords is None
