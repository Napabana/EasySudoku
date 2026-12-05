"""Scripted teaching protocol. Public conversation and accepted board re-enter each ephemeral turn."""

from .grader import single_moves


def turns(case):
    g = [row[:] for row in case["grid"]]
    h, w = case["box_rows"], case["box_cols"]
    rule, unit, index, r, c, value = next(single_moves(g, h, w))
    move = {
        "action": "place",
        "row": r,
        "col": c,
        "value": value,
        "rule_type": rule,
        "evidence": {
            "unit_type": unit,
            "unit_index": index,
            "cells": [{"row": r, "col": c}],
            "digits": [value],
        },
    }
    wrong = dict(move, value=value % len(g) + 1)
    advanced = [row[:] for row in g]
    advanced[r][c] = value
    return [
        dict(case, task="hint", user="Please give me a spoiler-free hint."),
        dict(
            case,
            task="verify",
            claim=wrong,
            labels={"conclusion_valid": False, "rule_valid": False},
            user="I tried this digit. Is my proposed move valid?",
        ),
        dict(
            case,
            task="verify",
            claim=move,
            labels={"conclusion_valid": True, "rule_valid": True},
            user="I corrected my attempt. Check my move and its reason.",
        ),
        dict(
            case,
            task="step",
            grid=advanced,
            user="I accept that placement. Give only the next step.",
        ),
        dict(
            case,
            task="hint",
            user="Undo the placement and give a hint on the restored board.",
        ),
    ]
