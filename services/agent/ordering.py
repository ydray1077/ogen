"""The order of the duties: the model ranks them and says when each is due; code keeps the list whole and in time order."""
WHEN = ("now", "today", "days", "later")


def arrange(lines: list, data: dict) -> tuple[list[dict], int]:
    """(the lines in order, each with `when`; how many were dropped as not applying to this event).
    A line the model forgot is kept, last: only an explicit "drop" removes a duty."""
    order, drop = data["order"], data.get("drop") or []
    if not isinstance(order, list) or not isinstance(drop, list):
        raise ValueError("order and drop must be lists")
    by_id = {f"m{i}": line for i, line in enumerate(lines) if isinstance(line, dict)}
    ranked: dict[str, str] = {}
    when = WHEN[0]
    for item in order:
        if not isinstance(item, dict) or item.get("id") not in by_id or item["id"] in ranked:
            continue
        when = item["when"] if item.get("when") in WHEN else when
        ranked[item["id"]] = when
    if by_id and not ranked:
        raise ValueError("order names none of the steps")
    dropped = {d["id"] for d in drop if isinstance(d, dict) and d.get("id") in by_id and d["id"] not in ranked}
    for i in by_id:
        if i not in ranked and i not in dropped:
            ranked[i] = max(ranked.values(), key=WHEN.index)
    ids = sorted(ranked, key=lambda i: WHEN.index(ranked[i]))      # stable: the model's order within each time
    return [{**by_id[i], "when": ranked[i]} for i in ids], len(dropped)
