from collections import Counter

from .access_records import evidence, integral


def dispatch_priority(row):
    detour = row.get("detour_minutes")
    sole = not (type(detour) is int and detour >= 0)
    wheelchairs = row.get("wheelchairs")
    if type(wheelchairs) is not int or wheelchairs < 0:
        wheelchairs = 0
    return sole, wheelchairs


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
                sole, wheelchairs = dispatch_priority(row)
                if wheelchairs:
                    item["wheelchairs"] = wheelchairs
                if not sole:
                    item["detour_minutes"] = row["detour_minutes"]
                # 复测名单按派人优先级排序：无绕行唯一入口优先，受影响轮椅数次之。
                found.append(((1, 0 if sole else 1, -wheelchairs, row["id"]), item))
        elif not measure.supports(request):
            excluded["floor_or_clearance"] += 1
        else:
            item = {"id": row["id"], "route": row["route"], "status": "confirmed",
                    "evidence": {"schema": measure.schema, "timestamp": measure.timestamp,
                                 "width_mm": measure.width_mm, "slope_bp": measure.slope_bp,
                                 "firmness": measure.firmness}}
            found.append(((0, measure.slope_bp, row["id"]), item))
    found.sort(key=lambda entry: entry[0])
    return {"items": [entry[1] for entry in found[:policy["limit"]]], "excluded": dict(excluded), "policy": policy["edition"]}
