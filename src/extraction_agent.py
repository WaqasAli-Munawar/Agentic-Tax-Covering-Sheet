"""
Invoice Extraction Agent V2
Uses OpenAI GPT-4o Vision to extract data from Pakistan tax invoices
"""
import os
import base64
import json
from pathlib import Path
from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List, Tuple
import re

from schemas import ExtractedInvoice


# =============================================================================
# EXTRACTION PROMPTS
# =============================================================================

EXTRACTION_SYSTEM_PROMPT = """You are an expert at extracting data from Pakistan tax invoices for Siemens Energy Pakistan.

CRITICAL EXTRACTION RULES:
1. Read ALL text carefully - numbers must be exact (no extra/missing digits)
2. NTN format is XXXXXXX-X (7 digits, hyphen, 1 digit)
3. Look for STRN/GST registration - formats include:
   - "BRB/XXXXX-XX" for Balochistan
   - "S XXXXXXX-X" or "S-XXXXXXX-X" for Sindh  
   - Numeric format like "32-77-8762-056-47"
4. AIMS Control Number is handwritten (8 digits, usually starts with 17, 19, 21)
5. For Siemens invoices, City/Province in covering sheet = Siemens office (usually Karachi/Sindh)

INVOICE TYPES:
- "SALES TAX INVOICE - BRA" = Balochistan Revenue Authority
- "SALES TAX INVOICE - KPRA" = Khyber Pakhtunkhwa Revenue Authority
- Invoice number starting with "2025-BRA" = BRA
- Invoice number starting with "S/KPRA" = KPRA

Return valid JSON only."""


EXTRACTION_USER_PROMPT = """Extract ALL information from this Pakistan tax invoice. Be VERY CAREFUL with numbers.

IMPORTANT:
- Double-check all numbers for accuracy (NTN, amounts, dates)
- Look for STRN/GST registration number (may be labeled as "STRN", "GST", "Sales Tax Reg", "BRB/", "S ")
- Find the handwritten AIMS Control Number (8 digits near RECEIVED stamp)
- Invoice header tells you the Revenue Board (BRA, KPRA, SRB, FBR)

Return JSON:
{
    "supplier_name": "Exact company name from invoice",
    "supplier_address": "Full address as shown",
    "supplier_city": "Karachi",
    "supplier_province": "Sindh",
    "supplier_ntn": "NTN number (format: XXXXXXX-X)",
    "supplier_strn": "STRN/GST/Sales Tax Registration (look carefully - BRB/, S prefix, etc.)",
    "supplier_gst_no": "Same as STRN if present",
    "supplier_pntn": "Provincial tax number if different from STRN",
    
    "invoice_number": "Exact invoice/serial number",
    "invoice_date": "YYYY-MM-DD format",
    
    "aims_control_no": "8-digit handwritten number (near RECEIVED stamp)",
    
    "description": "Description of goods/services",
    "quantity": 1,
    
    "base_amount": "Excl. Value / Amount before tax (NUMBER ONLY, verify digits)",
    "tax_rate": "Tax percentage (15, 16, 18, etc.)",
    "tax_amount": "Sales Tax amount (NUMBER ONLY, verify digits)", 
    "total_amount": "Net Value / Grand Total (NUMBER ONLY, verify digits)",
    
    "invoice_header_text": "Header like 'SALES TAX INVOICE - BRA'",
    "tax_type_label": "SST/FST/PST if shown",
    "invoice_prefix": "BRA/KPRA from invoice number",
    "registration_prefix": "BRB/S prefix from STRN",
    "detected_board_marker": "BRA/KPRA/SRB/FBR",
    
    "project_code": "Project code (WB-9A, NOR-112, etc.)",
    
    "is_exempted": false,
    "is_handwritten": false
}

VERIFY ALL NUMBERS ARE CORRECT - no extra or missing digits!"""


def extract_invoice_openai(
    image_path: str,
    api_key: Optional[str] = None
) -> Tuple[Optional[ExtractedInvoice], str]:
    """Extract invoice data using OpenAI GPT-4o Vision."""
    try:
        from openai import OpenAI
    except ImportError:
        return None, "OpenAI library not installed. Run: pip install openai"
    
    api_key = api_key or os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None, "OpenAI API key not provided"
    
    try:
        client = OpenAI(api_key=api_key)
        
        # Read and encode image
        result = encode_image(image_path)
        
        # Check if encode_image returned an error message
        if result[0] is None:
            error_msg = result[1] if len(result) > 1 and result[1] else "Failed to read/convert file"
            return None, error_msg
        
        image_data, media_type = result
        
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": EXTRACTION_USER_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{media_type};base64,{image_data}",
                                "detail": "high"
                            }
                        }
                    ]
                }
            ],
            max_tokens=2000,
            temperature=0.1
        )
        
        content = response.choices[0].message.content
        json_data = extract_json_from_response(content)
        
        if not json_data:
            return None, f"Failed to parse JSON from response: {content[:200]}..."
        
        invoice = json_to_extracted_invoice(json_data, image_path)
        return invoice, ""
        
    except Exception as e:
        return None, f"OpenAI API error: {str(e)}"


def encode_image(image_path: str) -> Tuple[Optional[str], str]:
    """Encode image to base64."""
    path = Path(image_path)
    if not path.exists():
        return None, "File not found"
    
    suffix = path.suffix.lower()
    
    # For PDFs, we MUST convert to image first
    if suffix == '.pdf':
        images = convert_pdf_to_images(image_path)
        if images:
            with open(images[0], 'rb') as f:
                return base64.b64encode(f.read()).decode('utf-8'), 'image/png'
        else:
            return None, "PDF conversion failed. Please install Poppler: choco install poppler (Windows) or apt install poppler-utils (Linux)"
    
    # For image files
    media_types = {
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.gif': 'image/gif',
        '.webp': 'image/webp'
    }
    media_type = media_types.get(suffix, 'image/png')
    
    with open(path, 'rb') as f:
        return base64.b64encode(f.read()).decode('utf-8'), media_type


def convert_pdf_to_images(pdf_path: str) -> List[str]:
    """Convert PDF to images using pdf2image (requires Poppler)."""
    try:
        from pdf2image import convert_from_path
        
        # On Windows, try to find poppler
        import platform
        poppler_path = None
        if platform.system() == 'Windows':
            # Common Poppler installation paths on Windows
            possible_paths = [
                r'C:\Program Files\poppler\bin',
                r'C:\Program Files\poppler-24.08.0\Library\bin',
                r'C:\poppler\bin',
                r'C:\tools\poppler\bin',
            ]
            for p in possible_paths:
                if Path(p).exists():
                    poppler_path = p
                    break
        
        # Convert PDF to images
        if poppler_path:
            images = convert_from_path(pdf_path, dpi=200, poppler_path=poppler_path)
        else:
            images = convert_from_path(pdf_path, dpi=200)
        
        output_paths = []
        for i, img in enumerate(images):
            import tempfile
            output_path = Path(tempfile.gettempdir()) / f"pdf_page_{i}.png"
            img.save(str(output_path), 'PNG')
            output_paths.append(str(output_path))
        return output_paths
        
    except ImportError:
        print("pdf2image not installed. Run: pip install pdf2image")
        return []
    except Exception as e:
        print(f"PDF conversion error: {e}")
        print("Make sure Poppler is installed:")
        print("  Windows: choco install poppler")
        print("  Linux: apt install poppler-utils")
        print("  Mac: brew install poppler")
        return []


def extract_json_from_response(content: str) -> Optional[dict]:
    """Extract JSON from API response."""
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass
    
    json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError:
            pass
    
    json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', content, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(0))
        except json.JSONDecodeError:
            pass
    
    return None


def parse_date(date_str: Optional[str]) -> date:
    """Parse date string to date object."""
    if not date_str:
        return date.today()
    
    formats = ['%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%d.%m.%Y', '%d-%b-%Y', '%d-%b-%y']
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt).date()
        except ValueError:
            continue
    return date.today()


def parse_amount(value) -> Decimal:
    """Parse amount to Decimal."""
    if value is None:
        return Decimal("0")
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    if isinstance(value, str):
        cleaned = re.sub(r'[^\d.-]', '', value)
        if cleaned:
            try:
                return Decimal(cleaned)
            except:
                pass
    return Decimal("0")


def json_to_extracted_invoice(data: dict, source_file: str) -> ExtractedInvoice:
    """Convert JSON dict to ExtractedInvoice."""
    invoice_date = parse_date(data.get('invoice_date'))
    base_amount = parse_amount(data.get('base_amount', 0))
    tax_rate = parse_amount(data.get('tax_rate', 15))
    tax_amount = parse_amount(data.get('tax_amount', 0))
    total_amount = parse_amount(data.get('total_amount', 0))
    
    if total_amount == 0 and base_amount > 0:
        total_amount = base_amount + tax_amount
    
    return ExtractedInvoice(
        supplier_name=data.get('supplier_name', 'Unknown Supplier'),
        supplier_address=data.get('supplier_address'),
        supplier_city=data.get('supplier_city'),
        supplier_province=data.get('supplier_province'),
        supplier_ntn=data.get('supplier_ntn'),
        supplier_strn=data.get('supplier_strn'),
        supplier_gst_no=data.get('supplier_gst_no'),
        supplier_pntn=data.get('supplier_pntn'),
        invoice_number=data.get('invoice_number', 'Unknown'),
        invoice_date=invoice_date,
        aims_control_no=data.get('aims_control_no'),
        description=data.get('description', 'Services'),
        quantity=int(data.get('quantity', 1) or 1),
        base_amount=base_amount,
        tax_rate=tax_rate,
        tax_amount=tax_amount,
        total_amount=total_amount,
        po_number=data.get('po_number'),
        whst_amount=parse_amount(data.get('whst_amount')) if data.get('whst_amount') else None,
        invoice_header_text=data.get('invoice_header_text'),
        tax_type_label=data.get('tax_type_label'),
        invoice_prefix=data.get('invoice_prefix'),
        registration_prefix=data.get('registration_prefix'),
        detected_board_marker=data.get('detected_board_marker'),
        project_code=data.get('project_code'),
        is_exempted=bool(data.get('is_exempted', False)),
        exemption_reference=data.get('exemption_reference'),
        extraction_confidence=float(data.get('extraction_confidence', 0.9)),
        is_handwritten=bool(data.get('is_handwritten', False)),
        source_file=source_file
    )


# =============================================================================
# DEMO INVOICE CREATION
# =============================================================================

def create_demo_invoice(scenario: str = "srb_15_registered") -> ExtractedInvoice:
    """Create demo invoices matching real-world examples."""
    
    scenarios = {
        "srb_5_travel": ExtractedInvoice(
            supplier_name="AEG Global Business Travel",
            supplier_address="Office#1204, Emerald Tower, Do-Talwar Clifton",
            supplier_city="Karachi",
            supplier_province="Sindh",
            supplier_ntn="2557161-3",
            supplier_strn="S2557161-3",
            supplier_gst_no="S2557161-3",
            invoice_number="KCIV00065087",
            invoice_date=date(2025, 12, 1),
            description="Meet & Assist Services - Visa Transaction Fees",
            quantity=1,
            base_amount=Decimal("27500"),
            tax_rate=Decimal("5"),
            tax_amount=Decimal("1375"),
            total_amount=Decimal("28875"),
            tax_type_label="SST",
            registration_prefix="S",
            detected_board_marker="SRB"
        ),
        
        "srb_8_transport": ExtractedInvoice(
            supplier_name="Pak Limousine Services (Pvt) Ltd",
            supplier_address="Plot # 35, Sector A, 5th Street, Main Korangi Road",
            supplier_city="Karachi",
            supplier_province="Sindh",
            supplier_ntn="1018920-3",
            supplier_strn="3277876118732",
            supplier_gst_no="S 1018920-3",
            invoice_number="202511021",
            invoice_date=date(2025, 11, 24),
            description="Rent-a-car services - SE GT GS Department Daily Karachi",
            quantity=1,
            base_amount=Decimal("126660"),
            tax_rate=Decimal("8"),
            tax_amount=Decimal("10133"),
            total_amount=Decimal("136793"),
            tax_type_label="SST",
            registration_prefix="S",
            detected_board_marker="SRB",
            project_code="KFW-Gharo"
        ),
        
        "srb_10_janitorial": ExtractedInvoice(
            supplier_name="Ishaq International Services",
            supplier_address="Office # 107, Al-Fiza Glass Tower, Gulshan-e-Iqbal",
            supplier_city="Karachi",
            supplier_province="Sindh",
            supplier_ntn="1306750-8",
            supplier_strn="S-1306750-8",
            supplier_gst_no="S-1306750-8",
            invoice_number="2423",
            invoice_date=date(2025, 3, 3),
            description="Janitorial Services - 01 Person as per Contract",
            quantity=1,
            base_amount=Decimal("85540"),
            tax_rate=Decimal("10"),
            tax_amount=Decimal("8554"),
            total_amount=Decimal("94094"),
            tax_type_label="SST",
            registration_prefix="S",
            detected_board_marker="SRB",
            project_code="KKI"
        ),
        
        "srb_15_registered": ExtractedInvoice(
            supplier_name="O.S. Services",
            supplier_address="R-49, Block-15, F.B. Area",
            supplier_city="Karachi",
            supplier_province="Sindh",
            supplier_ntn="2950004-4",
            supplier_strn="S2950004-4",
            supplier_gst_no="S2950004-4",
            invoice_number="1342",
            invoice_date=date(2025, 11, 19),
            description="Miscellaneous Works at KKI Grid Station",
            quantity=1,
            base_amount=Decimal("206500"),
            tax_rate=Decimal("15"),
            tax_amount=Decimal("30975"),
            total_amount=Decimal("237475"),
            tax_type_label="SST",
            registration_prefix="S",
            detected_board_marker="SRB",
            project_code="KKI"
        ),
        
        "srb_195_telecom": ExtractedInvoice(
            supplier_name="Dreams Network & Technology (Pvt) Ltd",
            supplier_address="C-89 2nd Floor, Phase-01",
            supplier_city="Karachi",
            supplier_province="Sindh",
            supplier_ntn="3785712-6",
            supplier_strn="1700378571213",
            supplier_gst_no="S3785712-6",
            invoice_number="SPECL-DNT-15184",
            invoice_date=date(2024, 8, 1),
            description="Internet Service Charges - DHABEJI CAMP-CIR-20MB",
            quantity=1,
            base_amount=Decimal("76000"),
            tax_rate=Decimal("19.5"),
            tax_amount=Decimal("14820"),
            total_amount=Decimal("90820"),
            tax_type_label="SST",
            registration_prefix="S",
            detected_board_marker="SRB",
            project_code="NOR-112"
        ),
        
        "fbr_15_registered": ExtractedInvoice(
            supplier_name="Pak Limousine Services (Pvt) Ltd",
            supplier_address="Plot # 35, Sector A, 5th Street",
            supplier_city="Karachi",
            supplier_province="Sindh",
            supplier_ntn="1018920-3",
            supplier_strn="3277876118732",
            invoice_number="202508080",
            invoice_date=date(2025, 9, 10),
            description="Rent-a-car services - Daily ISB Submit in Karachi",
            quantity=1,
            base_amount=Decimal("12517"),
            tax_rate=Decimal("15"),
            tax_amount=Decimal("1878"),
            total_amount=Decimal("14395"),
            tax_type_label="FST",
            detected_board_marker="FBR",
            project_code="NOR-112"
        ),
        
        "fbr_18_registered": ExtractedInvoice(
            supplier_name="Shaheen Traders",
            supplier_address="1-Km Abu Bakar Road, Rafia Abad Saggain Flyover",
            supplier_city="Lahore",
            supplier_province="Punjab",
            supplier_ntn="2397493-1",
            supplier_strn="32-77-8762-056-47",
            invoice_number="ZST18-2526",
            invoice_date=date(2025, 11, 24),
            description="Terminal Blocks, AC Panels - 220V Make Cabur Italy",
            quantity=1,
            base_amount=Decimal("229420"),
            tax_rate=Decimal("18"),
            tax_amount=Decimal("41296"),
            total_amount=Decimal("270716"),
            detected_board_marker="FBR",
            project_code="WB-9A"
        ),
        
        "fbr_25_registered": ExtractedInvoice(
            supplier_name="HAC & Sons",
            supplier_address="21, Adnan Centre Jeswani Street",
            supplier_city="Karachi",
            supplier_province="Sindh",
            supplier_ntn="1135326-7",
            supplier_strn="12-22-9999-050-91",
            invoice_number="24-K/SLT-11360",
            invoice_date=date(2025, 6, 16),
            description="Safety Shoe Desert SIP Camel SafetyJogger",
            quantity=1,
            base_amount=Decimal("50925"),
            tax_rate=Decimal("25"),
            tax_amount=Decimal("12731"),
            total_amount=Decimal("63656"),
            is_exempted=True,
            exemption_reference="Section 153 Income Tax Act",
            detected_board_marker="FBR",
            project_code="Dhabeji"
        ),
        
        "fbr_unregistered": ExtractedInvoice(
            supplier_name="Climax Services - Shamila Waseem",
            supplier_address="187/1/G, Block-2, PECHS",
            supplier_city="Karachi",
            supplier_province="Sindh",
            supplier_ntn="1191978-7",
            invoice_number="988",
            invoice_date=date(2025, 9, 25),
            description="Vehicle Maintenance - Tyre Dunlop Japan",
            quantity=1,
            base_amount=Decimal("144000"),
            tax_rate=Decimal("5"),
            tax_amount=Decimal("0"),
            total_amount=Decimal("144000"),
            is_handwritten=True,
            detected_board_marker="FBR",
            project_code="NOR-112"
        ),
        
        "pra_16_registered": ExtractedInvoice(
            supplier_name="NEPCON",
            supplier_address="20-A4 Punjab Govt Housing Society",
            supplier_city="Lahore",
            supplier_province="Punjab",
            supplier_ntn="7996605-6",
            supplier_strn="3277876147016",
            invoice_number="NEP-FIEDMC-GS/0324",
            invoice_date=date(2025, 11, 15),
            description="ETC Works at NOR-4387 Fiedmc 500/132kV Grid Station",
            quantity=1,
            base_amount=Decimal("23286795"),
            tax_rate=Decimal("16"),
            tax_amount=Decimal("3725887"),
            total_amount=Decimal("27012682"),
            tax_type_label="PST",
            detected_board_marker="PRA",
            project_code="NOR-4387"
        ),
        
        "bra_15_registered": ExtractedInvoice(
            supplier_name="Zain Electric Company",
            supplier_address="S-5 2nd Floor Rukhshanda Heights 8 km Multan Road",
            supplier_city="Karachi",  # Siemens office location used in covering sheet
            supplier_province="Sindh",  # Siemens office province used in covering sheet
            supplier_ntn="2364967-4",
            supplier_strn="BRB/50270-25",  # BRB prefix = Balochistan registration
            supplier_gst_no="BRB/50270-25",
            invoice_number="2025-BRA/53",
            invoice_date=date(2025, 11, 18),
            description="ETC Services (WB-09A-LORALAI) - Civil works",
            quantity=1,
            base_amount=Decimal("1976528"),
            tax_rate=Decimal("15"),
            tax_amount=Decimal("296479"),
            total_amount=Decimal("2273007"),
            invoice_header_text="SALES TAX INVOICE - BRA",
            invoice_prefix="BRA",
            registration_prefix="BRB",
            detected_board_marker="BRA",
            project_code="WB-9A",
            aims_control_no="17837906"
        ),
        
        "kpra_15_registered": ExtractedInvoice(
            supplier_name="Zain Electric Company",
            supplier_address="Rukhshanda Heights 2nd Floor, Suite # S-5",
            supplier_city="Lahore",
            supplier_province="Punjab",
            supplier_ntn="2364967-4",
            supplier_pntn="03-00-2364-967-16",
            invoice_number="S/KPRA/2025-010",
            invoice_date=date(2025, 10, 10),
            description="Civil works - WB-07D CIVIL WORKS BANNU",
            quantity=1,
            base_amount=Decimal("399247"),
            tax_rate=Decimal("15"),
            tax_amount=Decimal("59887"),
            total_amount=Decimal("459134"),
            invoice_header_text="SALES TAX INVOICE - KPRA",
            invoice_prefix="KPRA",
            detected_board_marker="KPRA",
            project_code="WB-07D"
        ),
    }
    
    return scenarios.get(scenario, scenarios["srb_15_registered"])


def get_demo_scenarios() -> List[str]:
    """Get list of available demo scenarios."""
    return [
        "srb_5_travel",
        "srb_8_transport", 
        "srb_10_janitorial",
        "srb_15_registered",
        "srb_195_telecom",
        "fbr_15_registered",
        "fbr_18_registered",
        "fbr_25_registered",
        "fbr_unregistered",
        "pra_16_registered",
        "bra_15_registered",
        "kpra_15_registered",
    ]


def get_scenario_description(scenario: str) -> str:
    """Get human-readable description of scenario."""
    descriptions = {
        "srb_5_travel": "SRB 5% - Travel/Transaction Fees (Input NOT Taken)",
        "srb_8_transport": "SRB 8% - Transport/Rent-a-car (Input NOT Taken)",
        "srb_10_janitorial": "SRB 10% - Janitorial Services (Input NOT Taken)",
        "srb_15_registered": "SRB 15% - Standard Services (Input Taken)",
        "srb_195_telecom": "SRB 19.5% - Telecom/Internet (Input Taken)",
        "fbr_15_registered": "FBR 15% - Federal Services (Input Taken)",
        "fbr_18_registered": "FBR 18% - Federal Supplies (Input Taken)",
        "fbr_25_registered": "FBR 25% - Federal Special Rate (Input Taken)",
        "fbr_unregistered": "FBR - Unregistered Vendor (Input NOT Taken)",
        "pra_16_registered": "PRA 16% - Punjab Services (Input Taken)",
        "bra_15_registered": "BRA 15% - Balochistan Services (Input Taken)",
        "kpra_15_registered": "KPRA 15% - KPK Services (Input Taken)",
    }
    return descriptions.get(scenario, scenario)