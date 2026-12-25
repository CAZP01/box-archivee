"""
Unit & Integration Tests untuk Adaptive Content Agent (FR-06 – FR-08):
- Persistent disk caching (0 API call pada cache hit)
- Invalidasi cache saat konten arsip berubah (content fingerprint)
- Perlindungan stale cache saat offline / kuota habis
- Rotasi multi-key Gemini otomatis saat terkena error 429 / ResourceExhausted
- Smart local NLP fallback tanpa API key (membedakan Hadir vs Absen)
- Kompatibilitas impor JSON keluaran `services/ai_pipeline/main_pipeline.py`
- Kompatibilitas skema API `AdaptiveMaterialOut` (backward-compatible)
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from schema.archive import AdaptiveMaterialOut
from services.adaptive_content_agent import (
    AdaptiveContentCacheStore,
    ArchiveContext,
    BoxArchiveAdaptiveAgent,
    LectureArchiveRepository,
    _AdaptiveContentLLMOutput,
    _LLMRecommendationItem,
    build_verified_reference_url,
    resolve_gemini_api_keys,
)


def _sample_llm_output(is_present: bool) -> _AdaptiveContentLLMOutput:
    if is_present:
        return _AdaptiveContentLLMOutput(
            overview=(
                "Anda sudah mengikuti dasar REST API dengan FastAPI. Selanjutnya fokus pada "
                "arsitektur produksi, async dependency injection, dan rate limiting."
            ),
            items=[
                _LLMRecommendationItem(
                    title="Async Dependency Injection & Background Tasks di FastAPI",
                    desc="Optimasi I/O non-blocking dan manajemen resource database pada FastAPI.",
                    focus_area="Pendalaman Konsep",
                    search_query="FastAPI async dependency injection best practices",
                    reference_platform="python_docs",
                ),
                _LLMRecommendationItem(
                    title="Desain Rate Limiting dan Caching untuk REST API",
                    desc="Strategi melindungi endpoint dari lonjakan trafik pada sistem kampus.",
                    focus_area="Studi Kasus Lanjutan",
                    search_query="REST API rate limiting caching architecture",
                    reference_platform="mdn",
                ),
            ],
            study_tips=[
                "Tambahkan unit test otomatis untuk setiap endpoint CRUD tugas buku.",
                "Ukur latensi endpoint async dibanding sync saat beban konkuren.",
            ],
        )
    return _AdaptiveContentLLMOutput(
        overview=(
            "Karena Anda tidak hadir, mulai dari pemahaman dasar metode HTTP, "
            "struktur request JSON, serta cara kerja validasi Pydantic di FastAPI."
        ),
        items=[
            _LLMRecommendationItem(
                title="Pengantar HTTP Methods (GET, POST, PUT, PATCH, DELETE)",
                desc="Memahami fungsi tiap metode HTTP dan kapan memilih PUT dibanding PATCH.",
                focus_area="Konsep Prasyarat",
                search_query="HTTP request methods GET POST PUT PATCH DELETE",
                reference_platform="mdn",
            ),
            _LLMRecommendationItem(
                title="Dasar Validasi Data Menggunakan Pydantic",
                desc="Langkah awal mendefinisikan model input dan membaca error validasi.",
                focus_area="Istilah Inti",
                search_query="Pydantic data validation Python tutorial",
                reference_platform="wikipedia_id",
            ),
        ],
        study_tips=[
            "Baca ringkasan 3 segmen terlebih dahulu sebelum membaca transkrip penuh.",
            "Tanyakan perbedaan PUT dan PATCH ke RAG Chatbot jika masih ragu.",
        ],
    )


def _make_isolated_agent(tmp_path: Path) -> BoxArchiveAdaptiveAgent:
    repo = LectureArchiveRepository(archives_dir=tmp_path / "archives")
    cache = AdaptiveContentCacheStore(cache_dir=tmp_path / "cache")
    repo.save_archive(
        lecture_id="L-101",
        course_name="Pemrograman Web",
        lecture_title="REST API dengan FastAPI",
        transcript=(
            "Hari ini kita belajar REST API dengan FastAPI dan validasi otomatis Pydantic "
            "serta Dependency Injection untuk autentikasi JWT."
        ),
        summary={
            "poin_utama_materi": [
                "REST memakai metode HTTP GET, POST, PUT, PATCH, DELETE.",
                "FastAPI memakai Pydantic untuk validasi request dan response.",
            ],
            "sesi_tanya_jawab": [
                "Apa beda PUT dan PATCH? PUT mengganti seluruh resource, PATCH sebagian."
            ],
            "tugas": ["Buat 3 endpoint CRUD resource buku dengan Pydantic."],
        },
    )
    return BoxArchiveAdaptiveAgent(
        archive_repo=repo,
        cache_store=cache,
        max_retries_per_key=2,
    )


def test_seeded_demo_archives_exist_and_load():
    repo = LectureArchiveRepository()
    for lecture_id in ("L-101", "L-103", "L-105"):
        ctx = repo.get_archive(lecture_id)
        assert ctx is not None, f"Seed arsip {lecture_id} harus tersedia"
        assert ctx.transcript
        assert len(ctx.summary.poin_utama_materi) >= 2


def test_local_fallback_differentiates_present_vs_absent(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    monkeypatch.setattr(
        "services.adaptive_content_agent.resolve_gemini_api_keys", lambda: []
    )

    agent = _make_isolated_agent(tmp_path)

    present = agent.get_adaptive_content_sync("L-101", is_present=True)
    absent = agent.get_adaptive_content_sync("L-101", is_present=False)

    assert present.material_type == "advanced_recommendation"
    assert present.is_present is True
    assert present.source == "fallback_local"
    assert present.cached is False
    assert "FastAPI" in present.content
    assert len(present.items) == 3
    assert len(present.links) == 3
    assert all(url.startswith("https://") for url in present.links)

    assert absent.material_type == "foundational_support"
    assert absent.is_present is False
    assert absent.source == "fallback_local"
    assert absent.cached is False
    assert absent.content != present.content
    assert any("wikipedia.org" in url for url in absent.links)

    # Fallback tidak boleh mengotori cache Gemini
    assert agent.cache_store.has_cache("L-101", True) is False
    assert agent.cache_store.has_cache("L-101", False) is False


def test_gemini_cache_hit_uses_zero_extra_api_calls(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "services.adaptive_content_agent.resolve_gemini_api_keys",
        lambda: ["fake-key-1"],
    )
    agent = _make_isolated_agent(tmp_path)

    call_log: list[tuple[str, bool]] = []

    def fake_invoke(*, api_key: str, is_present: bool, lecture_context: str, model_name: str | None = None):
        call_log.append((api_key, is_present))
        assert "FastAPI" in lecture_context
        return _sample_llm_output(is_present)

    monkeypatch.setattr(agent, "_invoke_gemini_structured_sync", fake_invoke)

    # 1. Panggilan pertama -> panggil Gemini & simpan ke cache disk
    first = agent.get_adaptive_content_sync("L-101", is_present=True)
    assert first.source == "gemini"
    assert first.cached is False
    assert first.material_type == "advanced_recommendation"
    assert len(call_log) == 1
    assert agent.cache_store.has_cache("L-101", True) is True

    # 2. Panggilan kedua (pengunjung pameran berikutnya) -> 0 API call!
    second = agent.get_adaptive_content_sync("L-101", is_present=True)
    assert second.source == "cache"
    assert second.cached is True
    assert second.content == first.content
    assert second.links == first.links
    assert len(call_log) == 1  # Tetap 1!

    # 3. Status Absen memiliki slot cache terpisah
    absent = agent.get_adaptive_content_sync("L-101", is_present=False)
    assert absent.source == "gemini"
    assert absent.material_type == "foundational_support"
    assert len(call_log) == 2

    # 4. Paksa refresh mengabaikan cache
    refreshed = agent.get_adaptive_content_sync(
        "L-101", is_present=True, force_refresh=True
    )
    assert refreshed.source == "gemini"
    assert refreshed.cached is False
    assert len(call_log) == 3


def test_fingerprint_invalidation_and_stale_cache_protection(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "services.adaptive_content_agent.resolve_gemini_api_keys",
        lambda: ["fake-key-1"],
    )
    agent = _make_isolated_agent(tmp_path)
    calls = 0

    def ok_invoke(*, api_key: str, is_present: bool, lecture_context: str, model_name: str | None = None):
        nonlocal calls
        calls += 1
        return _sample_llm_output(is_present)

    monkeypatch.setattr(agent, "_invoke_gemini_structured_sync", ok_invoke)

    # Simpan cache Gemini awal
    initial = agent.get_adaptive_content_sync("L-101", is_present=True)
    assert initial.source == "gemini"
    assert calls == 1

    # Ubah isi arsip -> fingerprint berubah
    agent.archive_repo.save_archive(
        lecture_id="L-101",
        course_name="Pemrograman Web",
        lecture_title="REST API dengan FastAPI (Revisi)",
        transcript="Transkrip baru yang diperbarui dengan topik OpenAPI dan OAuth2.",
        summary={"poin_utama_materi": ["OpenAPI otomatis di FastAPI."]},
    )

    # Simulasi pameran offline / API mati: harus tetap mengembalikan stale cache Gemini!
    def failing_invoke(*, api_key: str, is_present: bool, lecture_context: str, model_name: str | None = None):
        raise RuntimeError("429 ResourceExhausted: quota limit reached")

    monkeypatch.setattr(agent, "_invoke_gemini_structured_sync", failing_invoke)
    offline_res = agent.get_adaptive_content_sync("L-101", is_present=True)
    assert offline_res.source == "cache"
    assert offline_res.cached is True
    assert offline_res.content == initial.content


def test_multi_key_rotation_on_429_quota_error(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "services.adaptive_content_agent.resolve_gemini_api_keys",
        lambda: ["key-limit-1", "key-invalid-2", "key-sehat-3"],
    )
    agent = _make_isolated_agent(tmp_path)
    attempted_keys: list[str] = []

    def rotate_invoke(*, api_key: str, is_present: bool, lecture_context: str, model_name: str | None = None):
        attempted_keys.append(api_key)
        if api_key == "key-limit-1":
            raise RuntimeError("429 ResourceExhausted: daily quota exceeded")
        if api_key == "key-invalid-2":
            raise RuntimeError("403 PERMISSION_DENIED: API_KEY_INVALID")
        return _sample_llm_output(is_present)

    monkeypatch.setattr(agent, "_invoke_gemini_structured_sync", rotate_invoke)

    result = agent.get_adaptive_content_sync("L-101", is_present=True)
    assert result.source == "gemini"
    assert attempted_keys == ["key-limit-1", "key-invalid-2", "key-sehat-3"]


def test_resolve_gemini_api_keys_deduplicates_order(monkeypatch):
    monkeypatch.setattr(
        "services.adaptive_content_agent._load_env_files", lambda: None
    )
    monkeypatch.setenv("GEMINI_API_KEYS", "keyA, keyB ; keyA\nkeyC")
    monkeypatch.setenv("GEMINI_API_KEY", "keyB")
    assert resolve_gemini_api_keys() == ["keyA", "keyB", "keyC"]


def test_import_from_ai_pipeline_json_format(tmp_path: Path):
    pipeline_json = tmp_path / "output_hasil_kelas.json"
    pipeline_json.write_text(
        json.dumps(
            {
                "session_id": "sesi-akuntansi-01",
                "transkrip": "Akuntansi biaya membahas harga pokok proses dan harga pokok pesanan.",
                "ringkasan": {
                    "poin_utama_materi": ["Perbedaan harga pokok proses dan pesanan."],
                    "sesi_tanya_jawab": ["Kapan memakai harga pokok proses?"],
                    "tugas": ["Kerjakan latihan bab 3 minggu depan."],
                },
                "metadata": {"bahasa": "id"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    repo = LectureArchiveRepository(archives_dir=tmp_path / "archives")
    ctx = repo.import_from_pipeline_json(
        pipeline_json, course_name="Akuntansi Biaya", lecture_title="Harga Pokok Proses"
    )
    assert ctx.lecture_id == "sesi-akuntansi-01"
    assert ctx.course_name == "Akuntansi Biaya"
    assert len(ctx.summary.poin_utama_materi) == 1
    assert repo.get_archive("sesi-akuntansi-01") is not None


def test_pregenerate_and_async_schema_compatibility(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "services.adaptive_content_agent.resolve_gemini_api_keys",
        lambda: ["fake-key-1"],
    )
    agent = _make_isolated_agent(tmp_path)
    monkeypatch.setattr(
        agent,
        "_invoke_gemini_structured_sync",
        lambda *, api_key, is_present, lecture_context, model_name=None: _sample_llm_output(is_present),
    )

    pair = asyncio.run(agent.pregenerate_lecture("L-101"))
    assert set(pair.keys()) == {"hadir", "absen"}

    # Pastikan 100% kompatibel dengan Pydantic schema AdaptiveMaterialOut
    hadir_out = AdaptiveMaterialOut.model_validate(pair["hadir"].model_dump(mode="json"))
    absen_out = AdaptiveMaterialOut.model_validate(pair["absen"].model_dump(mode="json"))

    assert hadir_out.archive_id == "L-101"
    assert hadir_out.is_present is True
    assert hadir_out.material_type == "advanced_recommendation"
    assert len(hadir_out.items) == 2
    assert len(hadir_out.links) == 2

    assert absen_out.archive_id == "L-101"
    assert absen_out.is_present is False
    assert absen_out.material_type == "foundational_support"

    # Hapus cache satu per satu dan verifikasi
    assert agent.cache_store.clear("L-101", is_present=True) == 1
    assert agent.cache_store.has_cache("L-101", True) is False
    assert agent.cache_store.has_cache("L-101", False) is True


def test_unknown_lecture_raises_lookup_error(tmp_path: Path):
    agent = _make_isolated_agent(tmp_path)
    with pytest.raises(LookupError):
        agent.get_adaptive_content_sync("TIDAK-ADA-999", is_present=True)


def test_verified_reference_url_builder():
    assert build_verified_reference_url("FastAPI async", "python_docs").startswith(
        "https://docs.python.org/3/search.html?q="
    )
    assert build_verified_reference_url("HTTP PUT PATCH", "mdn").startswith(
        "https://developer.mozilla.org/en-US/search?q="
    )
    assert build_verified_reference_url("JWT token", "wikipedia_id").startswith(
        "https://id.wikipedia.org/w/index.php?search="
    )
    assert build_verified_reference_url("RAG evaluation", "scholar").startswith(
        "https://scholar.google.com/scholar?q="
    )
    assert build_verified_reference_url("contoh CRUD", "general").startswith(
        "https://www.google.com/search?q="
    )


def test_llm_output_schema_compatible_with_gemini_response_schema():
    schema_text = json.dumps(_AdaptiveContentLLMOutput.model_json_schema())
    assert "additionalProperties" not in schema_text
    assert "additional_properties" not in schema_text


def test_model_fallback_on_404_deprecated_model(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(
        "services.adaptive_content_agent.resolve_gemini_api_keys",
        lambda: ["fake-key-1"],
    )
    agent = _make_isolated_agent(tmp_path)
    agent.model_name = "gemini-2.5-flash"
    tried_models: list[str] = []

    def model_fallback_invoke(
        *, api_key: str, is_present: bool, lecture_context: str, model_name: str | None = None
    ):
        assert model_name is not None
        tried_models.append(model_name)
        if model_name == "gemini-2.5-flash":
            raise RuntimeError("404 NOT_FOUND: This model is no longer available to new users")
        return _sample_llm_output(is_present)

    monkeypatch.setattr(agent, "_invoke_gemini_structured_sync", model_fallback_invoke)

    res = agent.get_adaptive_content_sync("L-101", is_present=True)
    assert res.source == "gemini"
    assert res.model_used == "gemini-3.5-flash-lite"
    assert tried_models == ["gemini-2.5-flash", "gemini-3.5-flash-lite"]
    # Panggilan berikutnya (Absen) langsung memakai model yang berhasil tanpa ulang 404
    res_absent = agent.get_adaptive_content_sync("L-101", is_present=False)
    assert res_absent.source == "gemini"
    assert res_absent.model_used == "gemini-3.5-flash-lite"
    assert tried_models == ["gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-3.5-flash-lite"]
