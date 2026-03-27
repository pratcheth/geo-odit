from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class AnalyzerResult:
    score: float  # 0-100
    findings: dict = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)


class BaseAnalyzer(ABC):
    @abstractmethod
    async def analyze(self, url: str, html: str, **kwargs) -> AnalyzerResult:
        pass
