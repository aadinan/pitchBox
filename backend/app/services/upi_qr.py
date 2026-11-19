"""PitchBox Dynamic UPI QR Code Generator.

Generates dynamic UPI deep-link QR codes in-memory (< 10ms) without disk writes.
Embeds VPA, merchant payee name, calculated amount (₹100/hr advance), unique txn reference, and note.
"""
import io
import uuid
from dataclasses import dataclass
from typing import Optional
import qrcode
from PIL import Image


@dataclass
class UPIQRPayload:
    vpa: str           # e.g. pitchbox@upi
    payee_name: str    # e.g. PitchBox Sports
    amount: float      # e.g. 100.00 for 1hr advance
    txn_ref: str       # UUID4 unique reference
    note: str          # e.g. "Advance: 2hr slot 19:00"

    def to_uri(self) -> str:
        return (
            f"upi://pay?pa={self.vpa}"
            f"&pn={self.payee_name}"
            f"&am={self.amount:.2f}"
            f"&tr={self.txn_ref}"
            f"&tn={self.note}"
        )

    def __str__(self) -> str:
        return self.to_uri()


def generate_upi_qr_png(payload: UPIQRPayload, size: int = 256) -> bytes:
    """Generates a UPI deep-link QR code as PNG bytes.
    
    UPI URL format: upi://pay?pa={vpa}&pn={payee_name}&am={amount:.2f}&tr={txn_ref}&tn={note}
    Returns in-memory PNG bytes — no disk writes.
    """
    upi_url = (
        f"upi://pay?pa={payload.vpa}"
        f"&pn={payload.payee_name}"
        f"&am={payload.amount:.2f}"
        f"&tr={payload.txn_ref}"
        f"&tn={payload.note}"
    )

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=2,
    )
    qr.add_data(upi_url)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")
    pil_img = img.get_image() if hasattr(img, "get_image") else img

    if size and pil_img.size != (size, size):
        pil_img = pil_img.resize((size, size), Image.Resampling.NEAREST)

    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    return buf.getvalue()


def build_upi_payload(
    slot_id: Optional[str] = None,
    hours: int = 1,
    vpa: str = "",
    payee_name: str = "",
    advance_per_hour: int = 100,
    amount_rupees: Optional[float] = None,
    txn_ref: Optional[str] = None,
    txn_note: Optional[str] = None,
) -> UPIQRPayload:
    """Builds a UPIQRPayload for a slot payment."""
    ref = txn_ref or str(uuid.uuid4())
    amt = float(amount_rupees) if amount_rupees is not None else float(advance_per_hour * hours)
    note = txn_note or f"Advance: {hours}hr slot {str(slot_id or '')[:8]}"
    return UPIQRPayload(
        vpa=vpa,
        payee_name=payee_name,
        amount=amt,
        txn_ref=ref,
        note=note,
    )
