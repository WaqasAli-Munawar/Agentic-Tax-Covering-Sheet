"""
Tax Classification Engine V2 for Pakistan Revenue Boards
Based on 12 real-world examples from Siemens Energy Pakistan

CLASSIFICATION RULES SUMMARY:
=============================

UNIQUE TAX RATES (100% Certainty):
- 16%     → PRA (Punjab)
- 18%     → FBR (Federal)
- 25%     → FBR (Federal)
- 19.5%   → SRB (Sindh) - Telecom/Internet

SRB SPECIAL RATES (Input NEVER Taken):
- 5%      → SRB - Travel/Tourism/Transaction Fees
- 8%      → SRB - Transport/Logistics/Rent-a-car
- 10%     → SRB - Janitorial/Manpower Services
- 13%     → SRB - Legacy rate (specific services)

15% RATE (Requires Additional Detection):
- Check invoice header (KPRA, BRA markers)
- Check invoice number prefix (S/KPRA/, 2025-BRA/)
- Check GST/STRN prefix (S = Sindh, BRB = Balochistan)
- Check tax type label (SST = Sindh, FST = Federal)
- Default to FBR if no markers found

INPUT TAX RULES:
================
- SRB 5%, 8%, 10%, 13%: ALWAYS "Input Not Taken" (even if registered)
- All other rates: "Input Taken" if vendor is registered
- Unregistered vendors: ALWAYS "Input Not Taken"
"""

from decimal import Decimal
from typing import Tuple, Optional
from schemas import (
    ExtractedInvoice, ClassifiedInvoice, RevenueBoard, 
    InputTaxStatus, VendorRegistrationStatus, PurchaseNature
)


# =============================================================================
# TAX RATE MAPPINGS
# =============================================================================

# Unique tax rates that definitively identify the revenue board
UNIQUE_RATE_BOARDS = {
    Decimal("16"): RevenueBoard.PRA,    # Punjab only
    Decimal("18"): RevenueBoard.FBR,    # Federal only
    Decimal("25"): RevenueBoard.FBR,    # Federal only
}

# SRB special rates where input is NEVER taken
SRB_NO_INPUT_RATES = {
    Decimal("5"),     # Travel/Tourism/Transaction Fees
    Decimal("8"),     # Transport/Logistics/Rent-a-car
    Decimal("10"),    # Janitorial/Manpower Services
    Decimal("13"),    # Legacy rate
}

# SRB rates where input CAN be taken (if registered)
SRB_INPUT_RATES = {
    Decimal("15"),    # Standard services
    Decimal("19.5"),  # Telecom/Internet
    Decimal("20"),    # System display of 19.5%
}

# All valid tax rates
VALID_TAX_RATES = {
    Decimal("0"), Decimal("5"), Decimal("8"), Decimal("10"), 
    Decimal("13"), Decimal("15"), Decimal("16"), Decimal("18"), 
    Decimal("19.5"), Decimal("20"), Decimal("25")
}


# =============================================================================
# REVENUE BOARD DETECTION
# =============================================================================

def normalize_tax_rate(rate: Decimal) -> Decimal:
    """Normalize tax rate to standard values"""
    rate_float = float(rate)
    
    # Handle 19.5% vs 20% (both are SRB telecom rate)
    if 19 <= rate_float <= 20.5:
        return Decimal("19.5")
    
    # Round to nearest valid rate
    for valid_rate in VALID_TAX_RATES:
        if abs(rate_float - float(valid_rate)) < 0.5:
            return valid_rate
    
    return rate


def detect_revenue_board(invoice: ExtractedInvoice) -> Tuple[RevenueBoard, str]:
    """
    Detect the revenue board from invoice data.
    
    Returns:
        Tuple of (RevenueBoard, reasoning_string)
    """
    rate = normalize_tax_rate(invoice.tax_rate)
    
    # =========================================================================
    # STEP 1: Check unique tax rates (100% certainty)
    # =========================================================================
    if rate == Decimal("16"):
        return RevenueBoard.PRA, "Tax rate 16% is unique to Punjab Revenue Authority (PRA)"
    
    if rate == Decimal("18"):
        return RevenueBoard.FBR, "Tax rate 18% is unique to Federal Board of Revenue (FBR)"
    
    if rate == Decimal("25"):
        return RevenueBoard.FBR, "Tax rate 25% is unique to Federal Board of Revenue (FBR)"
    
    if rate in [Decimal("19.5"), Decimal("20")]:
        return RevenueBoard.SRB, "Tax rate 19.5%/20% is unique to Sindh Revenue Board (SRB) for telecom services"
    
    # =========================================================================
    # STEP 2: Check SRB special rates
    # =========================================================================
    if rate in SRB_NO_INPUT_RATES:
        return RevenueBoard.SRB, f"Tax rate {rate}% is a Sindh Revenue Board (SRB) special rate"
    
    # =========================================================================
    # STEP 3: For 15% rate, use additional markers
    # =========================================================================
    if rate == Decimal("15"):
        # Check KPRA indicators
        if invoice.get_kpk_indicator():
            return RevenueBoard.KPRA, "KPRA marker detected in invoice (15% KPK rate)"
        
        # Check BRA/Balochistan indicators
        if invoice.get_balochistan_indicator():
            return RevenueBoard.BRA, "BRA/Balochistan marker detected in invoice (15% BRA rate)"
        
        # Check Sindh indicators
        if invoice.get_sindh_indicator():
            return RevenueBoard.SRB, "Sindh marker (S prefix/SST) detected in invoice (15% SRB rate)"
        
        # Check invoice number prefix
        if invoice.invoice_number:
            inv_upper = invoice.invoice_number.upper()
            if 'KPRA' in inv_upper:
                return RevenueBoard.KPRA, f"Invoice number '{invoice.invoice_number}' contains KPRA marker"
            if 'BRA' in inv_upper:
                return RevenueBoard.BRA, f"Invoice number '{invoice.invoice_number}' contains BRA marker"
        
        # Check detected board marker
        if invoice.detected_board_marker:
            marker_upper = invoice.detected_board_marker.upper()
            if 'KPRA' in marker_upper:
                return RevenueBoard.KPRA, f"Board marker '{invoice.detected_board_marker}' indicates KPRA"
            if 'BRA' in marker_upper:
                return RevenueBoard.BRA, f"Board marker '{invoice.detected_board_marker}' indicates BRA"
            if 'SRB' in marker_upper or marker_upper.startswith('S'):
                return RevenueBoard.SRB, f"Board marker '{invoice.detected_board_marker}' indicates SRB"
        
        # Check tax type label
        if invoice.tax_type_label:
            label_upper = invoice.tax_type_label.upper()
            if label_upper == 'SST':
                return RevenueBoard.SRB, "Tax type label 'SST' (Sindh Sales Tax) detected"
            if label_upper == 'FST':
                return RevenueBoard.FBR, "Tax type label 'FST' (Federal Sales Tax) detected"
            if label_upper == 'PST':
                return RevenueBoard.PRA, "Tax type label 'PST' (Punjab Sales Tax) detected"
        
        # Default 15% to FBR
        return RevenueBoard.FBR, "15% rate with no provincial markers - defaulting to FBR"
    
    # =========================================================================
    # STEP 4: Default fallback
    # =========================================================================
    return RevenueBoard.FBR, f"Unknown rate {rate}% - defaulting to FBR"


# =============================================================================
# VENDOR REGISTRATION STATUS
# =============================================================================

def determine_vendor_registration(invoice: ExtractedInvoice) -> Tuple[VendorRegistrationStatus, str]:
    """
    Determine if vendor is registered for sales tax.
    
    A vendor is REGISTERED if they have:
    - GST Number (supplier_gst_no)
    - STRN Number (supplier_strn)
    - PNTN Number (supplier_pntn)
    
    Having only NTN is NOT sufficient for sales tax registration.
    """
    # Check for any sales tax registration
    has_gst = bool(invoice.supplier_gst_no and invoice.supplier_gst_no.strip() and invoice.supplier_gst_no != "0")
    has_strn = bool(invoice.supplier_strn and invoice.supplier_strn.strip() and invoice.supplier_strn != "0")
    has_pntn = bool(invoice.supplier_pntn and invoice.supplier_pntn.strip() and invoice.supplier_pntn != "0")
    
    if has_gst or has_strn or has_pntn:
        reg_numbers = []
        if has_gst:
            reg_numbers.append(f"GST: {invoice.supplier_gst_no}")
        if has_strn:
            reg_numbers.append(f"STRN: {invoice.supplier_strn}")
        if has_pntn:
            reg_numbers.append(f"PNTN: {invoice.supplier_pntn}")
        
        return (
            VendorRegistrationStatus.REGISTERED, 
            f"Vendor is registered - {', '.join(reg_numbers)}"
        )
    
    # Only NTN, no GST/STRN
    if invoice.supplier_ntn:
        return (
            VendorRegistrationStatus.UNREGISTERED,
            f"Vendor has NTN ({invoice.supplier_ntn}) but no GST/STRN registration"
        )
    
    return (
        VendorRegistrationStatus.UNREGISTERED,
        "No tax registration numbers found"
    )


# =============================================================================
# INPUT TAX STATUS
# =============================================================================

def determine_input_tax_status(
    revenue_board: RevenueBoard,
    tax_rate: Decimal,
    vendor_status: VendorRegistrationStatus
) -> Tuple[InputTaxStatus, str]:
    """
    Determine if input tax can be claimed.
    
    RULES:
    1. Unregistered vendor → ALWAYS "Input Not Taken"
    2. SRB special rates (5%, 8%, 10%, 13%) → ALWAYS "Input Not Taken"
    3. All other cases with registered vendor → "Input Taken"
    """
    rate = normalize_tax_rate(tax_rate)
    
    # Rule 1: Unregistered vendor
    if vendor_status == VendorRegistrationStatus.UNREGISTERED:
        return (
            InputTaxStatus.INPUT_NOT_TAKEN,
            "Unregistered vendor - input tax cannot be claimed"
        )
    
    # Rule 2: SRB special rates (Input NEVER taken regardless of registration)
    if revenue_board == RevenueBoard.SRB and rate in SRB_NO_INPUT_RATES:
        service_type = {
            Decimal("5"): "Travel/Tourism/Transaction fees",
            Decimal("8"): "Transport/Logistics/Rent-a-car",
            Decimal("10"): "Janitorial/Manpower services",
            Decimal("13"): "Legacy specific services",
        }.get(rate, "Special services")
        
        return (
            InputTaxStatus.INPUT_NOT_TAKEN,
            f"SRB {rate}% rate ({service_type}) - input not claimable even for registered vendors"
        )
    
    # Rule 3: Registered vendor with standard rate
    return (
        InputTaxStatus.INPUT_TAKEN,
        f"Registered vendor with {rate}% rate - input tax can be claimed"
    )


# =============================================================================
# PURCHASE NATURE CLASSIFICATION
# =============================================================================

def determine_purchase_nature(invoice: ExtractedInvoice) -> PurchaseNature:
    """
    Determine if purchase is Goods, Services, or Supplies.
    
    Based on description keywords.
    """
    desc_lower = invoice.description.lower() if invoice.description else ""
    
    # Services keywords
    service_keywords = [
        'service', 'services', 'civil works', 'etc works', 'installation',
        'maintenance', 'maintanance', 'repair', 'consulting', 'training',
        'security', 'janitorial', 'cleaning', 'rent-a-car', 'rent a car',
        'logistics', 'freight', 'transport', 'hotel', 'travel', 'visa',
        'internet', 'telecom', 'warehouse', 'supervision', 'inspection',
        'pantry', 'meet & assist', 'meet and assist'
    ]
    
    # Goods keywords
    goods_keywords = [
        'goods', 'material', 'equipment', 'parts', 'spare', 'tyre', 'tire',
        'battery', 'cable', 'panel', 'terminal', 'safety shoe', 'ppe',
        'stationery', 'furniture'
    ]
    
    # Check for services first (more common in examples)
    for keyword in service_keywords:
        if keyword in desc_lower:
            return PurchaseNature.SERVICES
    
    # Check for goods
    for keyword in goods_keywords:
        if keyword in desc_lower:
            return PurchaseNature.SUPPLIES  # Using SUPPLIES as seen in examples
    
    # Default to Services (most common in Siemens invoices)
    return PurchaseNature.SERVICES


# =============================================================================
# PROJECT CODE EXTRACTION
# =============================================================================

def extract_project_code(invoice: ExtractedInvoice) -> str:
    """
    Extract project code from invoice description or dedicated field.
    
    Common patterns:
    - WB-9A, WB-10B, WB-07D
    - NOR-112, NOR-4387
    - KKI, KFW-Gharo
    - FIEDMC, FIDMIC
    - Dhabeji, World Bank
    """
    # Check if project_code is already set
    if invoice.project_code:
        return invoice.project_code
    
    # Try to extract from description
    desc = invoice.description or ""
    
    import re
    
    # Pattern for WB-XXX
    wb_match = re.search(r'WB-?\d+[A-Z]?', desc, re.IGNORECASE)
    if wb_match:
        return wb_match.group().upper()
    
    # Pattern for NOR-XXX
    nor_match = re.search(r'NOR-?\d+', desc, re.IGNORECASE)
    if nor_match:
        return nor_match.group().upper()
    
    # Pattern for KKI
    if 'KKI' in desc.upper():
        return 'KKI'
    
    # Pattern for KFW
    kfw_match = re.search(r'KFW[- ]?\w+', desc, re.IGNORECASE)
    if kfw_match:
        return kfw_match.group().replace(' ', '-')
    
    # Pattern for FIEDMC/FIDMIC
    if 'FIEDMC' in desc.upper() or 'FIDMIC' in desc.upper():
        return 'FIEDMC'
    
    # Pattern for Dhabeji
    if 'DHABEJI' in desc.upper():
        return 'Dhabeji'
    
    # Pattern for World Bank
    if 'WORLD BANK' in desc.upper():
        return 'World Bank'
    
    # Default
    return "0"


# =============================================================================
# COST CENTRE DETERMINATION
# =============================================================================

def determine_cost_centre(invoice: ExtractedInvoice, project: str) -> str:
    """
    Determine cost centre based on project or other factors.
    
    Common cost centres from examples:
    - 670562: Most common (general)
    - 670653: KKI project
    - 670561: Dhabeji, specific projects
    - 670527: TP-1000
    - 670577: Security, Transaction fees
    """
    # Check if already set
    if invoice.cost_centre:
        return invoice.cost_centre
    
    # Project-based mapping
    project_upper = project.upper() if project else ""
    
    if 'KKI' in project_upper:
        return "670653"
    if 'DHABEJI' in project_upper:
        return "670561"
    if 'TP-1000' in project_upper:
        return "670527"
    
    # Description-based for security/transaction
    desc_lower = invoice.description.lower() if invoice.description else ""
    if 'security' in desc_lower or 'transaction' in desc_lower or 'visa' in desc_lower:
        return "670577"
    
    # Default
    return "670562"


# =============================================================================
# MAIN CLASSIFICATION FUNCTION
# =============================================================================

def classify_invoice(
    invoice: ExtractedInvoice,
    aims_control_no: Optional[str] = None
) -> ClassifiedInvoice:
    """
    Classify an extracted invoice according to Pakistan tax rules.
    
    Args:
        invoice: ExtractedInvoice object with raw data
        aims_control_no: Optional AIMS control number (if not in invoice)
    
    Returns:
        ClassifiedInvoice with all classification results
    """
    reasoning_parts = []
    
    # =========================================================================
    # STEP 1: Detect Revenue Board
    # =========================================================================
    revenue_board, board_reasoning = detect_revenue_board(invoice)
    reasoning_parts.append(f"Board: {board_reasoning}")
    
    # =========================================================================
    # STEP 2: Determine Vendor Registration Status
    # =========================================================================
    vendor_status, vendor_reasoning = determine_vendor_registration(invoice)
    reasoning_parts.append(f"Registration: {vendor_reasoning}")
    
    # =========================================================================
    # STEP 3: Determine Input Tax Status
    # =========================================================================
    input_status, input_reasoning = determine_input_tax_status(
        revenue_board, 
        invoice.tax_rate,
        vendor_status
    )
    reasoning_parts.append(f"Input Tax: {input_reasoning}")
    
    # =========================================================================
    # STEP 4: Determine Purchase Nature
    # =========================================================================
    purchase_nature = determine_purchase_nature(invoice)
    reasoning_parts.append(f"Nature: {purchase_nature.value}")
    
    # =========================================================================
    # STEP 5: Extract Project Code
    # =========================================================================
    project = extract_project_code(invoice)
    
    # =========================================================================
    # STEP 6: Determine Cost Centre
    # =========================================================================
    cost_centre = determine_cost_centre(invoice, project)
    
    # =========================================================================
    # STEP 7: Calculate Amounts Based on Registration Status
    # =========================================================================
    if vendor_status == VendorRegistrationStatus.REGISTERED:
        excl_value_registered = invoice.base_amount
        sales_tax_registered = invoice.tax_amount
        bill_amount_unregistered = Decimal("0")
        sales_tax_unregistered = Decimal("0")
    else:
        excl_value_registered = Decimal("0")
        sales_tax_registered = Decimal("0")
        # For unregistered: bill amount = total, sales tax = total (as seen in examples)
        bill_amount_unregistered = invoice.total_amount
        sales_tax_unregistered = invoice.total_amount
    
    # =========================================================================
    # STEP 8: Get AIMS Control Number
    # =========================================================================
    final_aims = aims_control_no or invoice.aims_control_no or ""
    
    # =========================================================================
    # STEP 9: Build Classified Invoice
    # =========================================================================
    classified = ClassifiedInvoice(
        extracted=invoice,
        revenue_board=revenue_board,
        input_tax_status=input_status,
        vendor_registration_status=vendor_status,
        purchase_nature=purchase_nature,
        excl_value_registered=excl_value_registered,
        sales_tax_registered=sales_tax_registered,
        bill_amount_unregistered=bill_amount_unregistered,
        sales_tax_unregistered=sales_tax_unregistered,
        whst=invoice.whst_amount or Decimal("0"),
        classification_reasoning=" | ".join(reasoning_parts),
        aims_control_no=final_aims,
        project=project,
        cost_centre=cost_centre
    )
    
    return classified


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_revenue_board_full_name(board: RevenueBoard) -> str:
    """Get full name of revenue board for display"""
    names = {
        RevenueBoard.FBR: "Federal Board of Revenue",
        RevenueBoard.SRB: "Sindh Revenue Board",
        RevenueBoard.PRA: "Punjab Revenue Authority",
        RevenueBoard.BRA: "Balochistan Revenue Authority",
        RevenueBoard.KPRA: "Khyber Pakhtunkhwa Revenue Authority",
    }
    return names.get(board, board.value)


def get_input_status_display(status: InputTaxStatus) -> str:
    """Get display format for input status"""
    return status.value


def get_vendor_status_display(status: VendorRegistrationStatus) -> str:
    """Get display format for vendor status"""
    return status.value


# =============================================================================
# BATCH CLASSIFICATION
# =============================================================================

def classify_invoices(
    invoices: list[ExtractedInvoice],
    aims_prefix: str = "178"
) -> list[ClassifiedInvoice]:
    """
    Classify multiple invoices.
    
    Args:
        invoices: List of extracted invoices
        aims_prefix: Prefix for auto-generated AIMS numbers
    
    Returns:
        List of classified invoices
    """
    classified = []
    
    for i, invoice in enumerate(invoices):
        # Generate AIMS if not present
        aims = invoice.aims_control_no
        if not aims:
            aims = f"{aims_prefix}{10001 + i}"
        
        classified_inv = classify_invoice(invoice, aims_control_no=aims)
        classified.append(classified_inv)
    
    return classified


def group_by_revenue_board(
    invoices: list[ClassifiedInvoice]
) -> dict[RevenueBoard, list[ClassifiedInvoice]]:
    """
    Group classified invoices by revenue board.
    
    Returns:
        Dictionary with revenue board as key and list of invoices as value
    """
    from collections import defaultdict
    
    grouped = defaultdict(list)
    for invoice in invoices:
        grouped[invoice.revenue_board].append(invoice)
    
    return dict(grouped)
