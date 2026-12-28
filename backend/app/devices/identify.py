"""Evidence-based identification. Every property carries its source and confidence.

confirmed    - Android reports it over an authorized ADB connection
probable     - an unauthenticated hint, such as a USB device name
unknown      - no usable evidence
conflicting  - sources disagree
"""

from .parsers import OPPO_VENDOR, UsbDevice

PROFILES = {"CPH2591": {"manufacturer": "OPPO", "name": "OPPO A18"}}


def identify(props: dict[str, str] | None, usb: UsbDevice | None, fastboot_product: str | None) -> dict:
    props = props or {}
    evidence: list[str] = []
    properties: list[dict] = []

    def add(name: str, value: str, source: str, confidence: str) -> None:
        properties.append({"name": name, "value": value, "source": source, "confidence": confidence})

    hinted = next((m for m in PROFILES if usb and any(m in n.upper() for n in usb.names)), None)
    if usb and usb.vendor_id == OPPO_VENDOR:
        evidence.append("USB vendor ID 22D9 is assigned to OPPO. It does not identify the model.")
        add("Manufacturer", "OPPO", "USB vendor ID", "probable")
    if hinted:
        evidence.append(f"The USB device name mentions {hinted}. A name alone is not proof.")
        add("Model", hinted, "USB device name", "probable")
    if fastboot_product:
        evidence.append(f"Fastboot reports product '{fastboot_product}'. This is not a retail model number.")
        add("Product codename", fastboot_product, "Fastboot", "probable")

    model = props.get("ro.product.model", "").strip()
    maker = props.get("ro.product.manufacturer", "").strip()
    brand = props.get("ro.product.brand", "").strip()

    if not model:
        status = "probable" if hinted else "unknown"
        label = f"Probably {PROFILES[hinted]['name']} ({hinted}), not confirmed" if hinted else "Model not confirmed"
        return _result(status, label, evidence, properties, None, maker or None, False)

    evidence.append(f"Android reports model '{model}', manufacturer '{maker or 'not reported'}'.")
    properties[:] = [p for p in properties if p["name"] not in ("Manufacturer", "Model")]
    profile = PROFILES.get(model.upper())
    maker_matches = bool(profile) and profile["manufacturer"].lower() in (maker.lower(), brand.lower())
    conflicts = []
    if profile and not maker_matches:
        conflicts.append(f"{model} is an {profile['manufacturer']} model, but Android reports maker '{maker}'.")
    if hinted and hinted != model.upper():
        conflicts.append(f"The USB name suggests {hinted}, but Android reports {model}.")
    evidence += conflicts

    confidence = "conflicting" if conflicts else "confirmed"
    add("Manufacturer", maker or "Not reported", "Android (ADB)", confidence if maker else "unknown")
    add("Model", model, "Android (ADB)", confidence)
    codename = props.get("ro.product.device", "").strip()
    if codename:
        add("Device codename", codename, "Android (ADB)", "confirmed")

    if conflicts:
        return _result("conflicting", "Conflicting information", evidence, properties, model, maker, False)
    if not maker:
        return _result("probable", f"Probably {model}", evidence, properties, model, None, False)
    supported = maker_matches
    name = f"{profile['name']} ({model.upper()})" if supported else f"{maker} {model}"
    return _result("confirmed", f"{name}, as reported by Android", evidence, properties, model, maker, supported)


def _result(status, label, evidence, properties, model, maker, supported) -> dict:
    return {
        "status": status,
        "label": label,
        "evidence": evidence,
        "properties": properties,
        "model": model,
        "manufacturer": maker,
        "supported": supported,
    }
