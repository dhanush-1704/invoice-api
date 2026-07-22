import re

from dateutil.parser import parse
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class Request(BaseModel):
    invoice_text: str


def extract_money(text):
    if text is None:
        return None
    text = text.replace(",", "")
    m = re.search(r"([0-9]+(?:\.[0-9]+)?)", text)
    return float(m.group(1)) if m else None


@app.get("/")
def home():
    return {"status": "running"}


@app.post("/extract")
def extract(req: Request):
    txt = req.invoice_text

    invoice_no = None
    vendor = None
    amount = None
    tax = None
    currency = None
    date = None

    patterns = [
        r"Invoice\s*(?:No|#)\s*[:]\s*([^\n]+)",
        r"Invoice\s*#\s*:\s*([^\n]+)",
    ]

    for p in patterns:
        m = re.search(p, txt, re.I)
        if m:
            invoice_no = m.group(1).strip()
            break

    vendor_patterns = [
        r"Vendor\s*:\s*([^\n]+)",
        r"Seller\s*:\s*([^\n]+)",
    ]

    for p in vendor_patterns:
        m = re.search(p, txt, re.I)
        if m:
            vendor = m.group(1).strip()
            break

    m = re.search(r"Date\s*:\s*([^\n]+)", txt, re.I)
    if m:
        try:
            date = parse(m.group(1)).date().isoformat()
        except Exception:
            pass

    subtotal = re.search(
        r"Subtotal.*?(Rs\.?|INR|USD)?\s*([0-9,]+\.\d+)",
        txt,
        re.I,
    )

    if subtotal:
        amount = float(subtotal.group(2).replace(",", ""))

    tax_match = re.search(
        r"(GST|VAT).*?(Rs\.?|INR|USD)?\s*([0-9,]+\.\d+)",
        txt,
        re.I,
    )

    if tax_match:
        tax = float(tax_match.group(3).replace(",", ""))

    if "USD" in txt.upper():
        currency = "USD"
    elif "INR" in txt.upper() or "RS" in txt.upper():
        currency = "INR"

    return {
        "invoice_no": invoice_no,
        "date": date,
        "vendor": vendor,
        "amount": amount,
        "tax": tax,
        "currency": currency,
    }
