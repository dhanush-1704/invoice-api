import json
import os

from dateutil.parser import parse
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google import genai
from pydantic import BaseModel

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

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


@app.get("/")
def home():
    return {"status": "running"}


@app.post("/extract")
def extract(req: Request):

    prompt = f"""
You are an invoice information extraction engine.

Extract ONLY these fields.

Return ONLY valid JSON.

Schema:

{{
  "invoice_no": string|null,
  "date": string|null,
  "vendor": string|null,
  "amount": number|null,
  "tax": number|null,
  "currency": string|null
}}

Rules:

- invoice_no = invoice number
- vendor = seller/vendor/company name
- amount = subtotal BEFORE tax
- tax = ONLY tax amount
- currency = ISO code such as INR USD EUR GBP
- date MUST be YYYY-MM-DD
- If date is not already ISO convert it.
- If a field is missing return null.
- Do NOT include explanations.
- Do NOT wrap JSON inside markdown.

Invoice:

{req.invoice_text}
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )

    text = response.text.strip()

    # Remove markdown if Gemini adds it
    text = text.replace("```json", "").replace("```", "").strip()

    try:
        data = json.loads(text)
    except Exception:
        data = {
            "invoice_no": None,
            "date": None,
            "vendor": None,
            "amount": None,
            "tax": None,
            "currency": None,
        }

    # Ensure all keys exist
    result = {
        "invoice_no": data.get("invoice_no"),
        "date": data.get("date"),
        "vendor": data.get("vendor"),
        "amount": data.get("amount"),
        "tax": data.get("tax"),
        "currency": data.get("currency"),
    }

    # Normalize date
    if result["date"]:
        try:
            result["date"] = parse(str(result["date"])).date().isoformat()
        except Exception:
            result["date"] = None

    # Normalize numeric fields
    for field in ["amount", "tax"]:
        if result[field] is not None:
            try:
                result[field] = float(result[field])
            except Exception:
                result[field] = None

    # Normalize currency
    if result["currency"]:
        result["currency"] = str(result["currency"]).upper()

    return result
