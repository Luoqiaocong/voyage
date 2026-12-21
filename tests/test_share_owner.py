"""测试行程分享的「本人访问 / 防自己复制自己」行为。"""
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.core.business import BusinessCode, ItineraryException
from app.modules.itinerary.share_service import ShareService


class _FakeDB:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1

    async def flush(self) -> None:
        pass

    async def rollback(self) -> None:
        pass


class _FakeItineraryRepo:
    def __init__(self, itinerary) -> None:
        self._itinerary = itinerary
        self.inserted: list[dict] = []

    async def get(self, _itinerary_id: int):
        return self._itinerary

    async def insert(self, **fields):
        self.inserted.append(fields)
        return SimpleNamespace(id=999, **fields)


class _FakeShareRepo:
    def __init__(self, share, owner) -> None:
        self._share = share
        self._owner = owner
        self.bump_calls = 0

    async def get_by_token(self, _token: str):
        return self._share

    async def get_owner(self, _owner_id: int):
        return self._owner

    async def bump_view_count(self, share) -> int:
        self.bump_calls += 1
        share.view_count = (share.view_count or 0) + 1
        return share.view_count


def _make_service(owner_id: int = 10, allow_copy: bool = True, view_count: int = 3):
    now = datetime.now(timezone.utc)
    itinerary = SimpleNamespace(
        id=42,
        user_id=owner_id,
        plan={"destination": "杭州", "days": 2},
        created_at=now,
        updated_at=now,
    )
    share = SimpleNamespace(
        id=7,
        itinerary_id=42,
        owner_id=owner_id,
        token="a" * 32,
        allow_copy=allow_copy,
        allow_edit=False,
        password_hash=None,
        expires_at=None,
        revoked_at=None,
        view_count=view_count,
    )
    owner = SimpleNamespace(id=owner_id, username="alice")
    share_repo = _FakeShareRepo(share, owner)
    itinerary_repo = _FakeItineraryRepo(itinerary)
    db = _FakeDB()
    svc = ShareService(share_repo=share_repo, itinerary_repo=itinerary_repo, db=db)
    return svc, share_repo, itinerary_repo


@pytest.mark.asyncio
async def test_owner_opening_own_share_marks_is_owner_and_skips_view_bump():
    svc, share_repo, _ = _make_service(owner_id=10, view_count=5)

    payload, _ = await svc.open_shared(token="a" * 32, password=None, viewer_id=10)

    assert payload["is_owner"] is True
    assert payload["view_count"] == 5
    assert share_repo.bump_calls == 0


@pytest.mark.asyncio
async def test_other_or_anonymous_viewer_bumps_view_count_and_not_owner():
    svc, share_repo, _ = _make_service(owner_id=10, view_count=5)

    anon_payload, _ = await svc.open_shared(token="a" * 32, password=None, viewer_id=None)
    assert anon_payload["is_owner"] is False
    assert anon_payload["view_count"] == 6

    other_payload, _ = await svc.open_shared(token="a" * 32, password=None, viewer_id=22)
    assert other_payload["is_owner"] is False
    assert other_payload["view_count"] == 7
    assert share_repo.bump_calls == 2


@pytest.mark.asyncio
async def test_owner_cannot_copy_own_shared_itinerary():
    svc, _, itinerary_repo = _make_service(owner_id=10, allow_copy=True)

    with pytest.raises(ItineraryException) as exc_info:
        await svc.copy_to_my_account(token="a" * 32, password=None, user_id=10)

    assert exc_info.value.code == BusinessCode.ITINERARY_SHARE_COPY_SELF.code
    assert itinerary_repo.inserted == []


@pytest.mark.asyncio
async def test_other_user_can_copy_shared_itinerary():
    svc, _, itinerary_repo = _make_service(owner_id=10, allow_copy=True)

    copied = await svc.copy_to_my_account(token="a" * 32, password=None, user_id=22)

    assert copied.id == 999
    assert len(itinerary_repo.inserted) == 1
    assert itinerary_repo.inserted[0]["user_id"] == 22
