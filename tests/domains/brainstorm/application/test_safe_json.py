"""LLM 응답에서 JSON을 안전하게 추출하는 헬퍼 테스트.

LLM마다 응답 형식이 미묘하게 달라서 (마크다운 코드펜스, 앞뒤 잡설 등) 강건한
파싱이 필요하다. 이 테스트는 운영에서 흔히 만나는 패턴을 회귀 방지로 고정한다.
"""

from app.domains.brainstorm.application.usecase.run_pipeline_usecase import _safe_json


def test_parses_clean_json() -> None:
    result = _safe_json('{"core_claim": "hello", "evidence": ["a", "b"]}')
    assert result["core_claim"] == "hello"
    assert result["evidence"] == ["a", "b"]


def test_strips_markdown_code_fence() -> None:
    text = '```json\n{"x": 1}\n```'
    assert _safe_json(text) == {"x": 1}


def test_strips_unlabeled_code_fence() -> None:
    text = '```\n{"x": 2}\n```'
    assert _safe_json(text) == {"x": 2}


def test_extracts_object_when_text_has_preamble() -> None:
    text = '여기 답이에요: {"x": 3} 끝'
    assert _safe_json(text) == {"x": 3}


def test_falls_back_to_raw_when_no_json() -> None:
    result = _safe_json("이건 그냥 텍스트")
    assert result == {"raw": "이건 그냥 텍스트"}


def test_handles_whitespace() -> None:
    assert _safe_json('   {"y": "z"}   ') == {"y": "z"}
