from datetime import date

from pydantic import BaseModel


class FunnelStep(BaseModel):
    stage: str
    count: int


class WeekCount(BaseModel):
    week_start: date
    count: int


class AnalyticsResponse(BaseModel):
    total: int
    funnel: list[FunnelStep]
    weekly: list[WeekCount]
