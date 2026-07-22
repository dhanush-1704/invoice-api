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


def extract_first(patterns, text):
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
        if match:
            return match.group(1).strip()
    return None


def extract_amount(patterns, text):
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            value = match.group(1)
            value = value.replace(",", "").replace(" ", "")
            try:
                return float(value)
            except:
                pass
    return None


@app.get("/")
def home():
    return {"status": "running"}


@app.post("/extract")
def extract(req: Request):

    text = req.invoice_text

    invoice_no = extract_first([
        r"Invoice\s*(?:No|Number|#|ID)\s*:?\s*([^\n]+)",
        r"Inv\s*No\s*:?\s*([^\n]+)",
        r"Invoice#\s*:?\s*([^\n]+)",
    ], text)

    vendor = extract_first([
        r"Vendor\s*:?\s*([^\n]+)",
        r"Vendor\s*Name\s*:?\s*([^\n]+)",
        r"Supplier\s*:?\s*([^\n]+)",
        r"Seller\s*:?\s*([^\n]+)",
        r"Company\s*:?\s*([^\n]+)",
        r"Merchant\s*:?\s*([^\n]+)",
        r"Sold\s*By\s*:?\s*([^\n]+)",
        r"Bill\s*From\s*:?\s*([^\n]+)",
        r"From\s*:?\s*([^\n]+)",
    ], text)

    raw_date = extract_first([
        r"Date\s*:?\s*([^\n]+)",
        r"Invoice\s*Date\s*:?\s*([^\n]+)",
        r"Issue\s*Date\s*:?\s*([^\n]+)",
    ], text)

    date = None
    if raw_date:
        try:
            date = parse(raw_date, dayfirst=True).date().isoformat()
        except:
            pass

    amount = extract_amount([
        r"Subtotal.*?([0-9,]+\.\d{2})",
        r"Sub\s*Total.*?([0-9,]+\.\d{2})",
        r"Amount\s*Before\s*Tax.*?([0-9,]+\.\d{2})",
        r"Net\s*Amount.*?([0-9,]+\.\d{2})",
    ], text)

    tax = extract_amount([
        r"GST.*?([0-9,]+\.\d{2})",
        r"VAT.*?([0-9,]+\.\d{2})",
        r"Tax.*?([0-9,]+\.\d{2})",
        r"CGST.*?([0-9,]+\.\d{2})",
        r"SGST.*?([0-9,]+\.\d{2})",
        r"IGST.*?([0-9,]+\.\d{2})",
    ], text)

    currency = None

    if re.search(r"\bINR\b|Rs\.?|₹", text, re.IGNORECASE):
        currency = "INR"
    elif re.search(r"\bUSD\b|\$", text, re.IGNORECASE):
        currency = "USD"
    elif re.search(r"\bEUR\b|€", text, re.IGNORECASE):
        currency = "EUR"
    elif re.search(r"\bGBP\b|£", text, re.IGNORECASE):
        currency = "GBP"

    return {
        "invoice_no": invoice_no,
        "date": date,
        "vendor": vendor,
        "amount": amount,
        "tax": tax,
        "currency": currency,
    }
