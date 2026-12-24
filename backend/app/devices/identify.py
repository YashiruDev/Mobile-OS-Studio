"""Model identification. Only Android's own properties can confirm a CPH2591."""

from .parsers import OPPO_VENDOR, UsbDevice

TARGET_MODEL = "CPH2591"


def identify(props: dict[str, str] | None, usb: UsbDevice | None, fastboot_product: str | None) -> dict:
    evidence: list[str] = []
    if usb and usb.vendor_id == OPPO_VENDOR:
        evidence.append("USB vendor ID 22D9 is assigned to OPPO. It does not identify the model.")
    if usb and any(TARGET_MODEL in name.upper() for name in usb.names):
        evidence.append(f"The USB device name mentions {TARGET_MODEL}. A name alone is not proof.")
    if fastboot_product:
        evidence.append(f"Fastboot reports product '{fastboot_product}'. This is not a retail model number.")

    model = (props or {}).get("ro.product.model", "").strip()
    maker = (props or {}).get("ro.product.manufacturer", "").strip()
    brand = (props or {}).get("ro.product.brand", "").strip()
    if model:
        evidence.append(f"Android reports model '{model}', manufacturer '{maker or 'not reported'}'.")
        if model.upper() != TARGET_MODEL:
            return _result("different_model", f"Not a {TARGET_MODEL}: reports {model}", evidence)
        if "oppo" in (maker.lower(), brand.lower()):
            return _result("confirmed", f"OPPO A18 ({TARGET_MODEL}), as reported by Android", evidence)
    return _result("unconfirmed", "Model not confirmed", evidence)


def _result(status: str, label: str, evidence: list[str]) -> dict:
    return {"status": status, "label": label, "evidence": evidence}
