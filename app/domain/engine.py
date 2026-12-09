from collections import Counter
from dataclasses import asdict

from .access_records import evidence, integral


def evaluate(query, records, policy, context):
    now = integral(query.get("minute"), "访问时刻", 0, 100000)
    request = {"width_mm": integral(query.get("width_mm", 850), "最小净宽", 400, 3000),
               "slope_bp": integral(query.get("slope_bp", 750), "最大坡度", 0, 3000),
               "firm": query.get("firm", True)}
    gate = query.get("zone")
    allow = query.get("allow_review", False)
    if gate is not None and not isinstance(gate, str) or type(allow) is not bool or type(request["firm"]) is not bool:
        raise ValueError("展区或地面要求格式有误")
    found, excluded = [], Counter()
    for row in records:
        if row.get("open") is not True or gate and gate != row.get("zone"):
            continue
        if not isinstance(row.get("route"), str):
            excluded["bad_route"] += 1
            continue
        measure, reason = evidence(row.get("surveys"), now, policy)
        if reason:
            excluded[reason] += 1
            if allow:
                item = {"id": row["id"], "route": row["route"], "status": "pending_manual_review", "reason": reason}
                found.append((1, 0, row["id"], item))
        elif not measure.supports(request):
            excluded["floor_or_clearance"] += 1
        else:
            item = {"id": row["id"], "route": row["route"], "status": "confirmed", "evidence": asdict(measure)}
            found.append((0, measure.slope_bp, row["id"], item))
    found.sort(key=lambda item: item[:-1])
    return {"items": [item[-1] for item in found[:policy["limit"]]], "excluded": dict(excluded), "policy": policy["edition"]}
