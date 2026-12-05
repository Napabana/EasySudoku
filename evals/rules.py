"""Check public witnesses against independently recomputed candidates."""

BASIC = {
    "naked_single",
    "hidden_single",
    "naked_pair",
    "naked_triple",
    "pointing",
    "claiming",
    "hidden_pair",
    "x_wing",
}


def check(rule, action, target, d, ev, topo, local):
    if not isinstance(rule, str) or rule not in BASIC:
        return None
    if not isinstance(ev, dict) or d not in local.get(target, ()):
        return False
    n = len(topo["row"])

    def indices(values, size, lo=0):
        return (
            isinstance(values, list)
            and len(values) == size
            and all(type(v) is int and lo <= v < n + lo for v in values)
            and len(set(values)) == size
        )

    digits = ev.get("digits")
    cells = ev.get("cells", [])
    if not isinstance(cells, list) or any(
        not isinstance(p, dict)
        or any(type(p.get(k)) is not int or not 0 <= p[k] < n for k in ("row", "col"))
        for p in cells
    ):
        return False
    coords = {(p["row"], p["col"]) for p in cells}
    if len(coords) != len(cells):
        return False

    def unit(typ, idx):
        if isinstance(typ, str) and typ in topo and type(idx) is int and 0 <= idx < n:
            return set(topo[typ][idx])
        return set()

    kind, index = ev.get("unit_type"), ev.get("unit_index")
    base = unit(kind, index)
    if rule == "naked_single":
        return (
            action == "place"
            and coords == {target}
            and local[target] == {d}
            and digits == [d]
            and (kind is None or target in base)
        )

    def locations(group, digit):
        return {p for p in group if digit in local.get(p, ())}

    if rule == "hidden_single":
        return (
            action == "place"
            and coords == {target}
            and digits == [d]
            and locations(base, d) == {target}
        )
    if action != "eliminate":
        return False
    if rule == "x_wing":
        axis = ev.get("base_type")
        bases, covers = ev.get("bases"), ev.get("covers")
        if (
            axis not in ("row", "col")
            or not indices(bases, 2)
            or not indices(covers, 2)
            or digits != [d]
        ):
            return False
        primary, secondary = (0, 1) if axis == "row" else (1, 0)
        return (
            target[primary] not in bases
            and target[secondary] in covers
            and all(
                {p[secondary] for p in locations(unit(axis, i), d)} == set(covers)
                for i in bases
            )
        )
    if not coords or not coords <= base or not coords <= local.keys():
        return False
    if rule in ("naked_pair", "naked_triple"):
        k = 2 if rule == "naked_pair" else 3
        return (
            len(coords) == k
            and indices(digits, k, 1)
            and d in digits
            and target in base - coords
            and set.union(*(local[p] for p in coords)) == set(digits)
        )
    if rule == "hidden_pair":
        return (
            len(coords) == 2
            and indices(digits, 2, 1)
            and target in coords
            and d not in digits
            and all(locations(base, v) for v in digits)
            and set.union(*(locations(base, v) for v in digits)) == coords
        )
    cover_kind = ev.get("cover_type")
    cover = unit(cover_kind, ev.get("cover_index"))
    allowed = (
        (kind == "box" and cover_kind in ("row", "col"))
        if rule == "pointing"
        else (kind in ("row", "col") and cover_kind == "box")
    )
    return (
        allowed
        and digits == [d]
        and len(coords) >= 2
        and coords == locations(base, d)
        and coords <= cover
        and target in cover - base
    )
