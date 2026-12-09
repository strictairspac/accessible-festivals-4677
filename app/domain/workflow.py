from .access_records import decode, equivalent, integral


def already_registered(record, feature):
    for item in record["surveys"]:
        try:
            seen = decode(item)
        except ValueError:
            continue
        if seen is not None and seen.timestamp == feature.timestamp and equivalent(seen, feature):
            return True
    return False


def apply(command, payload, records, policy, context):
    target = next((row for row in records if row["id"] == payload.get("route_id")), None)
    if target is None:
        raise ValueError("未知展道")
    revision = integral(payload.get("revision"), "路线修订", 1, 1000000)
    if command == "publish_survey":
        raw = payload.get("survey")
        feature = decode(raw)
        if not feature or feature.schema not in policy["supported"]:
            raise ValueError("未知巡测格式")
        if already_registered(target, feature):
            # 断网重试：同分钟等值读数已登记，直接确认，不重复登记。
            return {"changes": [], "response": {"id": target["id"], "revision": target["revision"],
                    "open": target["open"], "observations": len(target["surveys"]), "duplicate": True}}
        if revision != target["revision"]:
            raise ValueError("路线记录已新修订")
        observed = integral(payload.get("captured_by"), "交接分钟", 0, 100000)
        if feature.timestamp > observed:
            raise ValueError("巡测时间不得晚于收到时间")
        # 断网恢复后允许补传同分钟的晚到记录，但不得倒退到更早的分钟。
        if any(item["timestamp"] > feature.timestamp for item in target["surveys"]):
            raise ValueError("巡测时间必须推进")
        updated = {**target, "revision": revision + 1, "surveys": [*target["surveys"][-15:], raw]}
    elif command == "close_route":
        if revision != target["revision"]:
            raise ValueError("路线记录已新修订")
        if target.get("open") is not True:
            raise ValueError("展道已被关闭")
        reason = payload.get("reason")
        if not isinstance(reason, str) or not 3 <= len(reason.strip()) <= 90:
            raise ValueError("关闭展道需要交接原因")
        updated = {**target, "revision": revision + 1, "open": False, "reason": reason.strip()}
    else:
        raise ValueError("未知展道业务操作")
    return {"changes": [updated], "response": {"id": target["id"], "revision": updated["revision"],
            "open": updated["open"], "observations": len(updated["surveys"])}}
