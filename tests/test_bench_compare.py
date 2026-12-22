"""Сравнение двух прогонов замера (tools/bench.py compare)."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("bench", ROOT / "tools" / "bench.py")
bench = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench)


def row(qid, lang, ok, first=1000, total=5000, attempt=0, error=None):
    r = {"id": qid, "lang": lang, "kind": "grounded", "attempt": attempt, "ok": ok, "total_ms": total}
    if error:
        r["error"] = error
    else:
        r["first_token_ms"] = first
    return r


def test_counts_gains_losses_and_times():
    base = [row("ru-01", "ru", True, 3000, 8000), row("ru-02", "ru", False), row("uz-01", "uz", True)]
    cand = [row("ru-01", "ru", False, 2000, 6000), row("ru-02", "ru", True), row("uz-01", "uz", True)]
    out = bench.compare(base, cand, "e4b", "medgemma2")
    assert "база: e4b" in out and "кандидат: medgemma2" in out
    assert "стало верно (1): ru-02" in out
    assert "стало неверно (1): ru-01" in out
    total_line = next(line for line in out.splitlines() if line.startswith("все"))
    assert total_line.split()[1:4] == ["3", "2", "2"]


def test_majority_of_repeats_and_errors():
    base = [row("en-01", "en", True, attempt=i) for i in range(3)]
    cand = [
        row("en-01", "en", True, attempt=0),
        row("en-01", "en", False, attempt=1, error="stream:llm_error"),
        row("en-01", "en", False, attempt=2, error="stream:llm_error"),
    ]
    out = bench.compare(base, cand)
    assert "стало неверно (1): en-01" in out
    assert "0→2" in out


def test_questions_missing_from_one_run_are_listed_not_compared():
    out = bench.compare([row("ru-01", "ru", True), row("ru-09", "ru", True)], [row("ru-01", "ru", True)])
    assert "не сравнивались: ru-09" in out
    assert "стало неверно (0)" in out


def test_cli_reads_jsonl(tmp_path, capsys, monkeypatch):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    a.write_text(json.dumps(row("ru-01", "ru", False)) + "\n", encoding="utf-8")
    b.write_text(json.dumps(row("ru-01", "ru", True)) + "\n\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["bench", "compare", "--base", str(a), "--candidate", str(b)])
    bench.main()
    assert "стало верно (1): ru-01" in capsys.readouterr().out


def test_cli_compare_requires_both_files(monkeypatch):
    monkeypatch.setattr("sys.argv", ["bench", "compare", "--base", "x.jsonl"])
    with pytest.raises(SystemExit):
        bench.main()
