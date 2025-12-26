# Siemens Invoice Covering Sheet Automation V2

## Overview

Automated classification and PDF generation for Pakistan tax invoices, built from **12 real-world examples** from Siemens Energy Pakistan.

Supports all 5 Pakistan Revenue Boards:
- **FBR** - Federal Board of Revenue (18%, 25%, 15%)
- **SRB** - Sindh Revenue Board (5%, 8%, 10%, 15%, 19.5%)
- **PRA** - Punjab Revenue Authority (16%)
- **BRA** - Balochistan Revenue Authority (15%)
- **KPRA** - Khyber Pakhtunkhwa Revenue Authority (15%)

## Key Features

### ✅ Accurate Classification
- Unique tax rate detection (16% = PRA, 18% = FBR, etc.)
- Invoice marker detection (KPRA, BRA prefixes)
- GST/STRN prefix analysis (S = Sindh, BRB = Balochistan)
- Registered vs Unregistered vendor handling

### ✅ Correct Input Tax Rules
- SRB 5/8/10% → Input NOT Taken (even for registered vendors)
- SRB 15%/19.5% → Input Taken (if registered)
- All other boards → Input Taken (if registered)
- Unregistered vendors → Always Input NOT Taken

### ✅ Professional PDF Output
- Matches actual Siemens covering sheet format
- All 22 columns properly formatted
- Grouped by Revenue Board
- Auto-calculated totals

## Installation

### Windows
```bash
# 1. Clone/extract the project
cd siemens_poc_v2

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) Install Poppler for PDF extraction
choco install poppler

# 5. Run the app
streamlit run app.py
```

### Linux/Mac
```bash
# 1. Clone/extract the project
cd siemens_poc_v2

# 2. Create virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. (Optional) Install Poppler
# Ubuntu: sudo apt install poppler-utils
# Mac: brew install poppler

# 5. Run the app
streamlit run app.py
```

## Usage

### Demo Mode (No API Key Required)
1. Open the app in your browser (http://localhost:8501)
2. Go to **Demo Mode** tab
3. Select a Revenue Board and Invoice Type
4. Click **Process Demo Invoice**
5. View classification results
6. Download the generated PDF

### Process Real Invoices
1. Enter your OpenAI API key
2. Go to **Upload & Process** tab
3. Upload PDF/image files
4. Click **Process Uploaded Invoices**
5. Download individual or all covering sheets

## Tax Rate Classification Rules

| Tax Rate | Revenue Board | Input Tax Status |
|----------|---------------|------------------|
| 5% | SRB | ❌ Input NOT Taken |
| 8% | SRB | ❌ Input NOT Taken |
| 10% | SRB | ❌ Input NOT Taken |
| 13% | SRB | ❌ Input NOT Taken |
| 15% | Multiple* | ✅ Input Taken (if registered) |
| 16% | PRA | ✅ Input Taken (if registered) |
| 18% | FBR | ✅ Input Taken (if registered) |
| 19.5% | SRB | ✅ Input Taken (if registered) |
| 25% | FBR | ✅ Input Taken (if registered) |

*15% requires additional marker detection (KPRA/BRA/SRB/FBR)

## 15% Rate Detection Priority

1. **Invoice Header** - "SALES TAX INVOICE - KPRA/BRA"
2. **Invoice Number Prefix** - "S/KPRA/2025-010", "2025-BRA/53"
3. **GST/STRN Prefix** - "S" = Sindh, "BRB" = Balochistan
4. **Tax Type Label** - "SST" (Sindh), "FST" (Federal)
5. **Default** - FBR if no markers found

## Real Examples Built Into Demo

| Vendor | Rate | Board | Input Status |
|--------|------|-------|--------------|
| AEG Global Business Travel | 5% | SRB | ❌ Not Taken |
| Pak Limousine Services | 8% | SRB | ❌ Not Taken |
| Ishaq International Services | 10% | SRB | ❌ Not Taken |
| O.S. Services | 15% | SRB | ✅ Taken |
| Dreams Network & Technology | 19.5% | SRB | ✅ Taken |
| Pak Limousine Services | 15% | FBR | ✅ Taken |
| Shaheen Traders | 18% | FBR | ✅ Taken |
| HAC & Sons | 25% | FBR | ✅ Taken |
| Climax Services (Unregistered) | 5% | SRB | ❌ Not Taken |
| NEPCON | 16% | PRA | ✅ Taken |
| Zain Electric Company | 15% | BRA | ✅ Taken |
| Zain Electric Company | 15% | KPRA | ✅ Taken |

## Project Structure

```
siemens_poc_v2/
├── app.py                      # Streamlit web interface
├── requirements.txt            # Python dependencies
├── README.md                   # This file
├── test_classification_v2.py   # Test suite (14 tests)
└── src/
    ├── __init__.py
    ├── schemas.py              # Data models
    ├── tax_classifier.py       # Classification engine
    ├── covering_sheet_generator.py  # PDF generation
    └── extraction_agent.py     # AI extraction + demo data
```

## Running Tests

```bash
cd siemens_poc_v2
python test_classification_v2.py
```

Expected output:
```
============================================================
SIEMENS INVOICE CLASSIFICATION V2 - TEST SUITE
Based on 12 real-world examples
============================================================

✓ SRB 5% - AEG Travel - Input NOT Taken (even though registered)
✓ SRB 8% - Pak Limousine - Input NOT Taken (even though registered)
✓ SRB 10% - Ishaq International - Input NOT Taken (even though registered)
✓ SRB 15% - O.S. Services - Input Taken (registered vendor)
✓ SRB 19.5% - Dreams Network - Input Taken (telecom rate)
✓ FBR 15% - Pak Limousine (FST) - Input Taken
✓ FBR 18% - Shaheen Traders - Input Taken (unique FBR rate)
✓ FBR 25% - HAC & Sons - Input Taken (WHT exemption doesn't affect sales tax)
✓ FBR Unregistered - Climax Services - Input NOT Taken (no GST/STRN)
✓ PRA 16% - NEPCON - Input Taken (unique Punjab rate)
✓ BRA 15% - Zain Electric (BRA marker) - Input Taken
✓ KPRA 15% - Zain Electric (KPRA marker) - Input Taken
✓ Same vendor (Zain Electric) correctly classified to different boards
✓ Same vendor (Pak Limousine) with different rates correctly classified

============================================================
RESULTS: 14 passed, 0 failed out of 14 tests
============================================================
```

## Key Business Rules Learned

1. **Same vendor can appear in different Revenue Board sheets** based on the tax rate charged and invoice markers

2. **SRB special rates (5%, 8%, 10%)** - Input is NEVER taken regardless of vendor registration

3. **"EXEMPTED" on invoice** refers to Income Tax Withholding exemption (Section 153), NOT Sales Tax exemption

4. **Project codes** are extracted from invoice descriptions (WB-9A, NOR-112, KKI, etc.)

5. **AIMS Control Number** is handwritten on invoices and should be extracted

6. **Unregistered vendors** (no GST/STRN) always have Input NOT Taken

## Support

For issues or questions, contact the development team.

---

**Version:** 2.0.0  
**Built with:** Python, Streamlit, ReportLab, OpenAI GPT-4o  
**Based on:** 12 real-world Siemens Energy Pakistan invoices
