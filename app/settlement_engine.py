"""Who pays whom. All arithmetic is in whole paise, so balances always sum to exactly zero."""

from app.currency_utils import format_paise, parse_amount
from app.models import transfer_payload


def split_amount(total_paise, count):
    """Split a bill into `count` shares, in paise, for the participants in their listed order.

    Everyone gets the same whole-rupee share. Each leftover rupee goes to the next earlier name.
    A final part of a rupee (paise) goes to the name after those. The leftover is always below
    `count` rupees, so no name receives more than one extra rupee.
    """
    base = total_paise // (count * 100) * 100
    shares = [base] * count
    leftover = total_paise - base * count
    index = 0
    while leftover:
        extra = min(100, leftover)
        shares[index] += extra
        leftover -= extra
        index += 1
    return shares


def balances_for(expenses, members):
    """Net position per member in paise: positive is owed money, negative owes money."""
    balances = {member: 0 for member in members}
    for expense in expenses:
        total = parse_amount(expense["amount"])
        participants = expense["participants"] or list(members)
        balances[expense["payer"]] += total
        for person, share in zip(participants, split_amount(total, len(participants)), strict=True):
            balances[person] -= share
    return balances


def settle(expenses, members):
    """Transfers that clear every balance.

    Debtors pay in group order, and each debtor pays creditors in group order.
    """
    balances = balances_for(expenses, members)
    creditors = [[name, amount] for name, amount in balances.items() if amount > 0]
    transfers = []
    j = 0
    for debtor, balance in balances.items():
        owed = -balance
        while owed > 0:
            creditor, due = creditors[j]
            paid = min(owed, due)
            transfers.append(transfer_payload(debtor, creditor, format_paise(paid)))
            owed -= paid
            creditors[j][1] = due - paid
            if creditors[j][1] == 0:
                j += 1
    return transfers
