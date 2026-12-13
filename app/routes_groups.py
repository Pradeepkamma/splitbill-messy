from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.db import insert_group, require_group
from app.exceptions import InvalidInput, swallow
from app.models import group_payload

router = APIRouter()


def _is_filled(value):
    return isinstance(value, str) and bool(value.strip())


def _require_name(payload):
    """Validate a new group.

    Names are kept exactly as given, apostrophes included. Blank names are refused.
    """
    name = payload.get("name")
    if not _is_filled(name):
        raise InvalidInput("name must be a non-empty string")
    people = payload.get("participants")
    if not isinstance(people, list) or not people:
        raise InvalidInput("participants must be a non-empty list of names")
    if not all(_is_filled(person) for person in people):
        raise InvalidInput("every participant must be a non-empty string")
    if len(set(people)) != len(people):
        raise InvalidInput("participants must not repeat a name")
    return name, list(people)


@router.post("/groups")
@swallow
def post_group(payload: dict):
    name, participants = _require_name(payload)
    group_id = insert_group(name, participants)
    return JSONResponse(status_code=201, content=group_payload(group_id, name, participants))


@router.get("/groups/{group_id}")
@swallow
def read_group(group_id: int):
    return JSONResponse(content=require_group(group_id))
