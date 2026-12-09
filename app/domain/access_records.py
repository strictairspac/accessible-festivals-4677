from dataclasses import dataclass


def integral(value, label, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{label}不在范围")
    return value


@dataclass(frozen=True)
class Access:
    schema: int
    timestamp: int
    width_mm: int
    slope_bp: int
    firmness: str

    def supports(self, request):
        return (self.width_mm >= request["width_mm"] and self.slope_bp <= request["slope_bp"]
                and (not request["firm"] or self.firmness == "firm"))


def decode(raw):
    if not isinstance(raw, dict):
        raise ValueError("通行特征须为对象")
    version = integral(raw.get("schema"), "格式版本", 1, 99)
    observed = integral(raw.get("timestamp"), "巡测分钟", 0, 100000)
    if version == 1:
        width = integral(raw.get("width_cm"), "通行净宽", 40, 600) * 10
        slope = integral(raw.get("slope_pct"), "坡度百分数", 0, 30) * 100
        material = {True: "firm", False: "loose"}
        if type(raw.get("paved")) is not bool:
            raise ValueError("旧版铺装值无效")
        firmness = material[raw["paved"]]
    elif version == 2:
        width = integral(raw.get("width_mm"), "通行净宽", 400, 6000)
        slope = integral(raw.get("slope_bp"), "坡度基点", 0, 3000)
        firmness = raw.get("firmness")
        if firmness not in ("firm", "loose", "unknown"):
            raise ValueError("地面证据无效")
    else:
        return None
    return Access(version, observed, width, slope, firmness)


def evidence(records, now, policy):
    if not isinstance(records, list) or not records:
        return None, "no_survey"
    try:
        ready = [item for item in records if integral(item.get("timestamp"), "巡测分钟", 0, 100000) <= now]
        latest = max(ready, key=lambda item: item["timestamp"], default=None)
        if latest is None:
            return None, "no_survey"
        if any(item != latest and item["timestamp"] == latest["timestamp"] for item in ready):
            return None, "conflicting_survey"
        decoded = decode(latest)
        if decoded is None or decoded.schema not in policy["supported"]:
            return None, "unknown_schema"
        if now - decoded.timestamp > policy["max_age"]:
            return None, "old_survey"
    except (AttributeError, ValueError):
        return None, "bad_survey"
    return decoded, None
