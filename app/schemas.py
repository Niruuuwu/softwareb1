from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

ItemStatus = Literal["todo", "done", "discarded"]
ResourceKind = Literal["youtube", "page"]


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    notes: str | None = None
    status: ItemStatus = "todo"
    repo_url: HttpUrl | None = None


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    notes: str | None = None
    status: ItemStatus | None = None
    repo_url: HttpUrl | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    notes: str | None
    status: str
    repo_url: str | None
    enrichment_status: str
    created_at: datetime
    updated_at: datetime


class GithubSyncOut(BaseModel):
    repos_synced: int
    days_updated: int


class GithubRepoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    github_repo_id: int
    full_name: str
    description: str | None
    html_url: str
    default_branch: str | None
    pushed_at: datetime | None
    synced_at: datetime


class DailyActivityOut(BaseModel):
    date: date
    pushes: int


class SearchResultOut(BaseModel):
    kind: Literal["project", "resource", "topic"]
    id: int
    title: str | None
    url: str | None
    status: str
    score: float


class ResourceCreate(BaseModel):
    url: HttpUrl
    kind: ResourceKind = "youtube"
    title: str | None = Field(default=None, min_length=1, max_length=300)
    notes: str | None = None
    status: ItemStatus = "todo"


class ResourceUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    notes: str | None = None
    status: ItemStatus | None = None
    kind: ResourceKind | None = None


class ResourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: str
    url: str
    title: str | None
    notes: str | None
    status: str
    enrichment_status: str
    created_at: datetime
    updated_at: datetime


class GithubSyncOut(BaseModel):
    repos_synced: int
    days_updated: int


class GithubRepoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    github_repo_id: int
    full_name: str
    description: str | None
    html_url: str
    default_branch: str | None
    pushed_at: datetime | None
    synced_at: datetime


class DailyActivityOut(BaseModel):
    date: date
    pushes: int


class SearchResultOut(BaseModel):
    kind: Literal["project", "resource", "topic"]
    id: int
    title: str | None
    url: str | None
    status: str
    score: float


class TopicCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    notes: str | None = None
    status: ItemStatus = "todo"


class TopicUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    notes: str | None = None
    status: ItemStatus | None = None


class TopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    notes: str | None
    status: str
    enrichment_status: str
    created_at: datetime
    updated_at: datetime


class GithubSyncOut(BaseModel):
    repos_synced: int
    days_updated: int


class GithubRepoOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    github_repo_id: int
    full_name: str
    description: str | None
    html_url: str
    default_branch: str | None
    pushed_at: datetime | None
    synced_at: datetime


class DailyActivityOut(BaseModel):
    date: date
    pushes: int


class SearchResultOut(BaseModel):
    kind: Literal["project", "resource", "topic"]
    id: int
    title: str | None
    url: str | None
    status: str
    score: float
