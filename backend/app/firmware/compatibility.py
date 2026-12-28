"""Unknown is never treated as compatible."""


def check(firmware: dict, device: dict | None, region: str | None = None, current_android: str | None = None) -> dict:
    reasons: list[str] = []
    identity = (device or {}).get("identification") or {}

    def outcome(result: str) -> dict:
        return {"outcome": result, "reasons": reasons}

    if firmware["verification"].startswith("failed"):
        reasons.append("The file failed its integrity check.")
        return outcome("Incompatible")
    if identity.get("status") != "confirmed":
        reasons.append("The connected phone's model is not confirmed.")
        return outcome("Unknown")
    for label, key in (("Manufacturer", "manufacturer"), ("Model", "model")):
        if (identity.get(key) or "").upper() != firmware[key].upper():
            reasons.append(f"{label} differs: phone {identity.get(key)}, package {firmware[key]}.")
    if region and region.upper() != firmware["region"].upper():
        reasons.append(f"Region differs: phone {region}, package {firmware['region']}.")
    try:
        if current_android and int(firmware["android_version"].split(".")[0]) < int(current_android.split(".")[0]):
            reasons.append("The package has an older Android version. Anti-rollback protection may refuse it.")
    except ValueError:
        pass
    if reasons:
        return outcome("Incompatible")
    if firmware["verification"] != "SHA-256 matches":
        reasons.append("The file has not passed a SHA-256 check.")
        return outcome("Unknown")
    if not region:
        reasons.append("The phone's region could not be confirmed.")
        return outcome("Unknown")
    if firmware["trust"] != "app-verified":
        reasons.append(
            "These details were typed in by a user. The manufacturer must confirm the package, its "
            "authorization and its anti-rollback level."
        )
        return outcome("Requires manufacturer verification")
    reasons.append("Model, region, integrity and publisher details all match.")
    return outcome("Compatible")
