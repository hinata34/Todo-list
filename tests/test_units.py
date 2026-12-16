from app.core.security import (
    ACCESS_TOKEN,
    REFRESH_TOKEN,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models import Task, TaskStatus
from app.services.task import apply_status


def test_hash_and_verify_password():
    password_hash = hash_password("secret123")
    assert password_hash != "secret123"
    assert verify_password("secret123", password_hash)
    assert not verify_password("secret124", password_hash)


def test_same_password_different_hashes():
    assert hash_password("secret123") != hash_password("secret123")


def test_decode_tokens():
    assert decode_token(create_access_token(7), ACCESS_TOKEN) == 7
    assert decode_token(create_refresh_token(7), REFRESH_TOKEN) == 7


def test_decode_wrong_type():
    assert decode_token(create_access_token(7), REFRESH_TOKEN) is None
    assert decode_token(create_refresh_token(7), ACCESS_TOKEN) is None


def test_decode_garbage():
    assert decode_token("abc.def.ghi", ACCESS_TOKEN) is None
    assert decode_token("", ACCESS_TOKEN) is None


def test_apply_status():
    task = Task(status=TaskStatus.NEW)
    apply_status(task, TaskStatus.DONE)
    assert task.status == TaskStatus.DONE
    assert task.completed_at is not None

    apply_status(task, TaskStatus.IN_PROGRESS)
    assert task.status == TaskStatus.IN_PROGRESS
    assert task.completed_at is None
