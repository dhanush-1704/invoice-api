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


def extract_amount_sum(patterns, text):
    """Sum all matches across all patterns (used for tax lines like CGST+SGST+IGST)."""
    total = 0.0
    found = False
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            value = match.group(1).replace(",", "").replace(" ", "")
            try:
                total += float(value)
                found = True
            except:
                pass
    return round(total, 2) if found else None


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
        r"Bill\s*From\s*:?\s*([^\n]+)",
        r"Sold\s*By\s*:?\s*([^\n]+)",
        r"Vendor\s*Name\s*:?\s*([^\n]+)",
        r"Vendor\s*:?\s*([^\n]+)",
        r"Supplier\s*:?\s*([^\n]+)",
        r"Seller\s*:?\s*([^\n]+)",
        r"Company\s*:?\s*([^\n]+)",
        r"Merchant\s*:?\s*([^\n]+)",
        r"From\s*:?\s*([^\n]+)",
    ], text)

    raw_date = extract_first([
        r"Invoice\s*Date\s*:?\s*([^\n]+)",
        r"Issue\s*Date\s*:?\s*([^\n]+)",
        r"Date\s*:?\s*([^\n]+)",
    ], text)

    date = None
    if raw_date:
        try:
            # Default to month-first (MM/DD/YYYY) parsing. dateutil still
            # correctly resolves unambiguous dates (e.g. day > 12)
            # regardless of this flag, so this only changes behavior for
            # genuinely ambiguous numeric dates.
            date = parse(raw_date, dayfirst=False).date().isoformat()
        except Exception:
            pass

    currency_symbol_pattern = r"(?:USD|INR|EUR|GBP|Rs\.?|₹|\$|€|£)?"

    amount = extract_amount([
        rf"Sub\s*Total\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
        rf"Subtotal\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
        rf"Amount\s*Before\s*Tax\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
        rf"Net\s*Amount\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
    ], text)

    # Try summing split tax lines first (CGST + SGST + IGST), since many
    # Indian invoices list these as separate line items rather than a
    # single combined "Tax" figure.
    tax = extract_amount_sum([
        rf"CGST\s*(?:@?\s*[\d.]+%)?\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
        rf"SGST\s*(?:@?\s*[\d.]+%)?\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
        rf"IGST\s*(?:@?\s*[\d.]+%)?\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
    ], text)

    # Fall back to a single generic tax/VAT/GST line if no split tax found.
    if tax is None:
        tax = extract_amount([
            rf"GST\s*(?:@?\s*[\d.]+%)?\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
            rf"VAT\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
            rf"Tax\s*:?\s*{currency_symbol_pattern}\s*([0-9,]+\.\d{{2}})",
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
