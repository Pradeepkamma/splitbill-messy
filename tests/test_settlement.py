"""Splitting and settlement rules from SPEC.md, plus regressions for the old float arithmetic."""

import pytest

from app.settlement_engine import balances_for, settle, split_amount
from seed_data import load


def test_spec_example_leftover_rupee_goes_to_first_name(group, spend, transfers):
    gid = group()
    spend(gid, "Asha", "100.00", ["Dev", "Rhea", "Asha"])
    assert transfers(gid) == [("Dev", "Asha", "34.00"), ("Rhea", "Asha", "33.00")]


def test_omitted_participants_split_across_group_in_group_order(group, spend, transfers):
    gid = group(["Rhea", "Dev", "Asha"])
    expense = spend(gid, "Asha", "100.00")
    assert expense["participants"] == ["Rhea", "Dev", "Asha"]
    assert transfers(gid) == [("Rhea", "Asha", "34.00"), ("Dev", "Asha", "33.00")]


def test_listed_order_beats_group_order(group, spend, transfers):
    gid = group(["Dev", "Rhea", "Asha"])
    spend(gid, "Asha", "100.00", ["Rhea", "Dev", "Asha"])
    assert transfers(gid) == [("Dev", "Asha", "33.00"), ("Rhea", "Asha", "34.00")]


def test_payer_listed_first_keeps_the_leftover_rupee(group, spend, transfers):
    gid = group()
    spend(gid, "Asha", "100.00", ["Asha", "Dev", "Rhea"])
    assert transfers(gid) == [("Dev", "Asha", "33.00"), ("Rhea", "Asha", "33.00")]


def test_each_leftover_rupee_goes_to_the_next_earlier_name(group, spend, transfers):
    gid = group(["A", "B", "C", "D"])
    spend(gid, "D", "10.00")
    assert transfers(gid) == [("A", "D", "3.00"), ("B", "D", "3.00"), ("C", "D", "2.00")]


def test_paying_only_for_yourself_creates_no_transfer(group, spend, transfers):
    gid = group()
    spend(gid, "Asha", "100.00", ["Asha"])
    assert transfers(gid) == []


def test_payer_outside_the_participants_is_owed_the_full_amount(group, spend, transfers):
    gid = group()
    spend(gid, "Asha", "100.00", ["Dev", "Rhea"])
    assert transfers(gid) == [("Dev", "Asha", "50.00"), ("Rhea", "Asha", "50.00")]


def test_repeated_bills_do_not_lose_paise(group, spend, transfers):
    # The float version paid 99.99 each and left Asha 0.03 short.
    gid = group()
    for _ in range(3):
        spend(gid, "Asha", "100.00")
    assert transfers(gid) == [("Dev", "Asha", "102.00"), ("Rhea", "Asha", "99.00")]


def test_seed_data_mixes_participant_orders(client, transfers):
    gid = load(client)
    assert transfers(gid) == [("Dev", "Asha", "67.00"), ("Rhea", "Asha", "66.00")]


def test_debts_between_two_payers_net_out(group, spend, transfers):
    gid = group()
    spend(gid, "Asha", "90.00")
    spend(gid, "Dev", "30.00")
    assert transfers(gid) == [("Dev", "Asha", "10.00"), ("Rhea", "Asha", "40.00")]


def test_one_debtor_can_pay_several_creditors(group, spend, transfers):
    gid = group(["A", "B", "C", "D"])
    spend(gid, "A", "40.00")
    spend(gid, "B", "20.00")
    assert transfers(gid) == [("C", "A", "15.00"), ("D", "A", "10.00"), ("D", "B", "5.00")]


def test_paise_after_the_whole_rupees_go_to_the_next_name(group, spend, transfers):
    gid = group()
    spend(gid, "Asha", "100.50")
    assert transfers(gid) == [("Dev", "Asha", "34.00"), ("Rhea", "Asha", "33.50")]


def test_bill_smaller_than_a_rupee_each(group, spend, transfers):
    gid = group()
    spend(gid, "Asha", "0.50")
    assert transfers(gid) == [("Dev", "Asha", "0.50")]


@pytest.mark.parametrize(
    "total, count, expected",
    [
        (10000, 3, [3400, 3300, 3300]),
        (9900, 3, [3300, 3300, 3300]),
        (1000, 4, [300, 300, 200, 200]),
        (10050, 3, [3400, 3350, 3300]),
        (50, 3, [50, 0, 0]),
        (199, 2, [100, 99]),
        (25075, 1, [25075]),
    ],
)
def test_split_amount(total, count, expected):
    assert split_amount(total, count) == expected


@pytest.mark.parametrize("count", range(1, 8))
def test_split_amount_always_adds_up_and_differs_by_at_most_a_rupee(count):
    for total in range(1, 2500, 7):
        shares = split_amount(total, count)
        assert sum(shares) == total
        assert shares == sorted(shares, reverse=True)
        assert shares[0] - shares[-1] <= 100


def test_balances_always_sum_to_zero():
    members = ["A", "B", "C"]
    expenses = [
        {"payer": "A", "amount": "100.00", "participants": ["A", "B", "C"]},
        {"payer": "B", "amount": "7.31", "participants": ["C", "A"]},
        {"payer": "C", "amount": "0.01", "participants": []},
    ]
    balances = balances_for(expenses, members)
    assert sum(balances.values()) == 0
    paid_out = sum(int(item["amount"].replace(".", "")) for item in settle(expenses, members))
    assert paid_out == sum(value for value in balances.values() if value > 0)


def test_no_expenses_means_no_transfers():
    assert settle([], ["Dev", "Rhea"]) == []
