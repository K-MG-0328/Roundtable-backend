from dataclasses import dataclass, field


@dataclass
class SynthesisResult:
    """5단계 종합 결과."""

    consensus: list[str] = field(default_factory=list)
    majority_view: list[str] = field(default_factory=list)
    open_disputes: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    summary: str = ""
