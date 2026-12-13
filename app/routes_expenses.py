from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.currency_utils import format_paise, parse_amount
from app.db import insert_expense, list_expenses, require_group
from app.exceptions import InvalidInput, swallow
from app.models import expense_payload
from app.notifications import format_summary
from app.settlement_engine import settle

router = APIRouter()


def _check_participants(chosen, members):
    """Omitted participants means the whole group, in the group's order."""
    if chosen is None:
        return list(members)
    if not isinstance(chosen, list) or not chosen:
        raise InvalidInput("participants must be a non-empty list of group members")
    unknown = [person for person in chosen if not isinstance(person, str) or person not in members]
    if unknown:
        raise InvalidInput(f"not in the group: {unknown}")
    if len(set(chosen)) != len(chosen):
        raise InvalidInput("participants must not repeat a name")
    return list(chosen)


def _check_expense(payload, members):
    payer = payload.get("payer")
    if not isinstance(payer, str) or payer not in members:
        raise InvalidInput("payer must be a member of the group")
    amount = parse_amount(payload.get("amount"))
    description = payload.get("description")
    if description is None:
        description = ""
    if not isinstance(description, str):
        raise InvalidInput("description must be a string")
    participants = _check_participants(payload.get("participants"), members)
    return payer, format_paise(amount), description.strip(), participants


@router.post("/groups/{group_id}/expenses")
@swallow
def post_expense(group_id: int, payload: dict):
    group = require_group(group_id)
    payer, amount, description, participants = _check_expense(payload, group["participants"])
    expense_id = insert_expense(group_id, payer, amount, description, participants)
    return JSONResponse(
        status_code=201,
        content=expense_payload(expense_id, payer, amount, description, participants),
    )


@router.get("/groups/{group_id}/settlement")
@swallow
def read_settlement(group_id: int):
    group = require_group(group_id)
    expenses = list_expenses(group_id)
    return JSONResponse(content={"transfers": settle(expenses, group["participants"])})


@router.get("/groups/{group_id}/summary")
@swallow
def read_summary(group_id: int):
    group = require_group(group_id)
    transfers = settle(list_expenses(group_id), group["participants"])
    return JSONResponse(content={"summary": format_summary(group["name"], transfers)})
