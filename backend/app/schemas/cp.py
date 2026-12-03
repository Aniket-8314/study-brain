from pydantic import BaseModel, Field


class CPSyncIn(BaseModel):
    handle: str | None = None
    include_problemset: bool = False
    problemset_limit: int = Field(default=300, ge=10, le=2000)


class CPSyncOut(BaseModel):
    handle: str
    rating: int
    submissions_added: int
    problems_upserted: int


class TopicWeaknessOut(BaseModel):
    topic_id: int
    topic_name: str
    domain: str
    weakness: float
    attempts: int
    failures: int


class HeatmapRow(BaseModel):
    topic_name: str
    weakness: float
    weeks: list[int]


class CPWeaknessOut(BaseModel):
    rating: int
    topics: list[TopicWeaknessOut]
    heatmap: list[HeatmapRow]


class ProblemOut(BaseModel):
    id: int
    external_id: str | None = None
    title: str | None = None
    difficulty: int | None = None
    url: str
    topic: str | None = None
    score: float | None = None


class MistakeIn(BaseModel):
    category: str = Field(min_length=1)
    note: str | None = None


class MistakeOut(BaseModel):
    id: int
    item_id: int
    category: str | None = None
    note: str | None = None


class StressTestIn(BaseModel):
    problem_summary: str = Field(min_length=5)
    constraints: str = "N <= 10^5"
    language: str = Field(default="cpp", pattern="^(cpp|python)$")


class StressTestOut(BaseModel):
    generator_code: str
    instructions: str


class LeetCodeSyncIn(BaseModel):
    username: str = Field(min_length=1)
    limit: int = Field(default=15, ge=1, le=30)


class LeetCodeSyncOut(BaseModel):
    username: str
    submissions_added: int


class ManualProblemIn(BaseModel):
    title: str = Field(min_length=1)
    slug: str | None = None
    source: str = "leetcode"
    difficulty: int | None = None
    tags: list[str] = Field(default_factory=list)
    verdict: str = "OK"
