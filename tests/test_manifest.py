"""llm/manifest.json (справочная копия для публикации) совпадает с тем, что реально скачивает scripts/setup_llm.py (config.yaml)."""
import json

from app import config, llm_server


def manifest():
    return json.loads((config.ROOT / "llm" / "manifest.json").read_text(encoding="utf-8"))


def test_manifest_matches_config():
    c, m = config.load()["llm_core"], manifest()
    assert m["model"]["sha256"] == c["model_sha256"] and m["model"]["file"] == c["model_file"] and m["model"]["repo"] == c["model_repo"]
    assert m["model"]["url"] == f"https://huggingface.co/{c['model_repo']}/resolve/main/{c['model_file']}" and m["model"]["size"] > 1_000_000_000
    assert m["llama_server"]["build"] == c["llama_cpp_build"]
    assert set(m["llama_server"]["assets"]) == set(c["llama_cpp_assets"]) >= {"windows-cpu", "linux-cpu", "macos-arm64", "macos-x64"}
    for key, a in m["llama_server"]["assets"].items():
        cfg_a = c["llama_cpp_assets"][key]
        assert a["file"] == cfg_a["file"] and a["sha256"] == cfg_a["sha256"] and a["size"] > 1_000_000
        assert a["url"] == f"https://github.com/ggml-org/llama.cpp/releases/download/{c['llama_cpp_build']}/{a['file']}"


def test_manifest_has_only_official_links():
    m = manifest()
    urls = [m["model"]["url"]] + [a["url"] for a in m["llama_server"]["assets"].values()]
    assert all(u.startswith(("https://huggingface.co/", "https://github.com/ggml-org/llama.cpp/")) for u in urls)


def test_platform_key_is_in_config(monkeypatch):
    keys = set(config.load()["llm_core"]["llama_cpp_assets"])
    assert llm_server.platform_key() in keys or llm_server.platform_key().startswith(("macos", "windows", "linux"))
    monkeypatch.setattr(llm_server.sys, "platform", "darwin")
    monkeypatch.setattr(llm_server.platform, "machine", lambda: "arm64")
    assert llm_server.platform_key() == "macos-arm64" and "macos-arm64" in keys
    monkeypatch.setattr(llm_server.platform, "machine", lambda: "x86_64")
    assert llm_server.platform_key() == "macos-x64"
