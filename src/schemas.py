"""
Pydantic Data Models for Siemens Invoice Covering Sheet Automation V2
Based on real-world examples from Siemens Energy Pakistan
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List
from decimal import Decimal
from datetime import date
from enum import Enum


class RevenueBoard(str, Enum):
    """Pakistan Revenue Boards"""
    FBR = "FBR"      # Federal Board of Revenue (18%, 15%, 25%)
    SRB = "SRB"      # Sindh Revenue Board (5%, 8%, 10%, 13%, 15%, 19.5%)
    PRA = "PRA"      # Punjab Revenue Authority (16%)
    BRA = "BRA"      # Balochistan Revenue Authority (15%)
    KPRA = "KPRA"    # Khyber Pakhtunkhwa Revenue Authority (15%)


class InputTaxStatus(str, Enum):
    """Input Tax Classification"""
    INPUT_TAKEN = "Input Taken"
    INPUT_NOT_TAKEN = "Input Not Taken"


class PurchaseNature(str, Enum):
    """Nature of Purchase"""
    GOODS = "Goods"
    SERVICES = "Services"
    SUPPLIES = "Supplies"  # Added based on real examples


class VendorRegistrationStatus(str, Enum):
    """Vendor Registration Status"""
    REGISTERED = "Registered"
    UNREGISTERED = "Un-Registered"  # Changed to match actual format


class TaxType(str, Enum):
    """Tax Type Labels from Invoices"""
    SST = "SST"      # Sindh Sales Tax
    FST = "FST"      # Federal Sales Tax
    PST = "PST"      # Punjab Sales Tax / Provincial Sales Tax
    GST = "GST"      # General Sales Tax
    SALES_TAX = "Sales Tax"  # Generic


class ExtractedInvoice(BaseModel):
    """Raw extracted data from invoice PDF - Enhanced for V2"""
    
    # =========================================================================
    # SUPPLIER INFORMATION
    # =========================================================================
    supplier_name: str = Field(..., description="Full company/vendor name")
    supplier_address: Optional[str] = Field(None, description="Street address")
    supplier_city: Optional[str] = Field(None, description="City name")
    supplier_province: Optional[str] = Field(None, description="Province (Sindh, Punjab, Balochistan, KPK, Islamabad)")
    
    # Tax Registration Numbers
    supplier_ntn: Optional[str] = Field(None, description="National Tax Number (XXXXXXX-X)")
    supplier_strn: Optional[str] = Field(None, description="Sales Tax Registration Number")
    supplier_gst_no: Optional[str] = Field(None, description="GST Number (may have S prefix for Sindh)")
    supplier_pntn: Optional[str] = Field(None, description="Provincial Tax Number")
    
    # =========================================================================
    # INVOICE DETAILS
    # =========================================================================
    invoice_number: str = Field(..., description="Invoice/Bill number")
    invoice_date: date = Field(..., description="Invoice date")
    
    # AIMS Control Number (handwritten on invoice)
    aims_control_no: Optional[str] = Field(None, description="AIMS Control Number (8 digits, starts with 17/19/21)")
    
    # =========================================================================
    # LINE ITEMS (simplified - main description)
    # =========================================================================
    description: str = Field(..., description="Description of goods/services")
    quantity: int = Field(default=1, description="Quantity (usually 1 for covering sheet)")
    
    # =========================================================================
    # AMOUNTS (in PKR)
    # =========================================================================
    base_amount: Decimal = Field(..., description="Amount BEFORE tax (Exclusive value)")
    tax_rate: Decimal = Field(..., description="Tax percentage (5, 8, 10, 13, 15, 16, 18, 19.5, 25)")
    tax_amount: Decimal = Field(..., description="Sales tax amount")
    total_amount: Decimal = Field(..., description="Grand total including tax")
    
    # =========================================================================
    # OPTIONAL AMOUNTS
    # =========================================================================
    po_number: Optional[str] = Field(None, description="Purchase Order number")
    whst_amount: Optional[Decimal] = Field(None, description="Withholding Sales Tax")
    retention_amount: Optional[Decimal] = Field(None, description="Retention amount (common in construction)")
    advance_it: Optional[Decimal] = Field(None, description="Advance Income Tax (15%)")
    
    # =========================================================================
    # REVENUE BOARD DETECTION MARKERS
    # =========================================================================
    # Invoice Header Detection
    invoice_header_text: Optional[str] = Field(None, description="Header text like 'SALES TAX INVOICE - KPRA'")
    
    # Tax Type Label
    tax_type_label: Optional[str] = Field(None, description="SST, FST, PST, GST label on invoice")
    
    # Invoice Number Prefix Detection
    invoice_prefix: Optional[str] = Field(None, description="Prefix like KPRA, BRA from invoice number")
    
    # GST/STRN Prefix Detection
    registration_prefix: Optional[str] = Field(None, description="S (Sindh), BRB (Balochistan) prefix")
    
    # Detected Board Marker (combined)
    detected_board_marker: Optional[str] = Field(None, description="Primary revenue board indicator detected")
    
    # =========================================================================
    # PROJECT & COST CENTRE
    # =========================================================================
    project_code: Optional[str] = Field(None, description="Project code (WB-9A, NOR-112, KKI, etc.)")
    cost_centre: Optional[str] = Field(None, description="Cost centre (670562, 670653, etc.)")
    
    # =========================================================================
    # EXEMPTION HANDLING
    # =========================================================================
    is_exempted: bool = Field(default=False, description="True if EXEMPTED for WHT (not sales tax)")
    exemption_reference: Optional[str] = Field(None, description="Section reference (e.g., Section 153)")
    
    # =========================================================================
    # QUALITY & METADATA
    # =========================================================================
    extraction_confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    is_handwritten: bool = Field(default=False, description="True if invoice appears handwritten")
    source_file: Optional[str] = Field(None, description="Original PDF filename")
    
    @field_validator('tax_rate')
    @classmethod
    def validate_tax_rate(cls, v):
        """Ensure tax rate is in valid range"""
        valid_rates = [0, 5, 8, 10, 13, 15, 16, 18, 19.5, 20, 25]
        # Allow close matches (for floating point)
        if not any(abs(float(v) - rate) < 0.5 for rate in valid_rates):
            # Still allow, but log warning
            pass
        if v < 0 or v > 100:
            raise ValueError(f"Tax rate {v} is outside valid range 0-100")
        return v
    
    @field_validator('base_amount', 'tax_amount', 'total_amount')
    @classmethod
    def validate_amounts(cls, v):
        """Ensure amounts are non-negative"""
        if v < 0:
            raise ValueError(f"Amount {v} cannot be negative")
        return v
    
    def has_gst_registration(self) -> bool:
        """Check if vendor has GST/STRN registration"""
        return bool(self.supplier_strn or self.supplier_gst_no or self.supplier_pntn)
    
    def get_sindh_indicator(self) -> bool:
        """Check for Sindh registration indicators"""
        indicators = [
            self.supplier_gst_no and self.supplier_gst_no.upper().startswith('S'),
            self.supplier_strn and self.supplier_strn.upper().startswith('S'),
            self.registration_prefix and self.registration_prefix.upper() == 'S',
            self.tax_type_label and self.tax_type_label.upper() == 'SST',
        ]
        return any(indicators)
    
    def get_balochistan_indicator(self) -> bool:
        """Check for Balochistan registration indicators"""
        indicators = [
            self.supplier_strn and 'BRB' in self.supplier_strn.upper(),
            self.registration_prefix and 'BRB' in self.registration_prefix.upper(),
            self.invoice_prefix and 'BRA' in self.invoice_prefix.upper(),
            self.detected_board_marker and 'BRA' in self.detected_board_marker.upper(),
        ]
        return any(indicators)
    
    def get_kpk_indicator(self) -> bool:
        """Check for KPK/KPRA registration indicators"""
        indicators = [
            self.invoice_header_text and 'KPRA' in self.invoice_header_text.upper(),
            self.invoice_prefix and 'KPRA' in self.invoice_prefix.upper(),
            self.invoice_number and 'KPRA' in self.invoice_number.upper(),
            self.detected_board_marker and 'KPRA' in self.detected_board_marker.upper(),
        ]
        return any(indicators)


class ClassifiedInvoice(BaseModel):
    """Invoice after tax classification - V2"""
    
    # Original extraction
    extracted: ExtractedInvoice
    
    # =========================================================================
    # CLASSIFICATION RESULTS
    # =========================================================================
    revenue_board: RevenueBoard
    input_tax_status: InputTaxStatus
    vendor_registration_status: VendorRegistrationStatus
    purchase_nature: PurchaseNature
    
    # =========================================================================
    # CALCULATED AMOUNTS (based on registration status)
    # =========================================================================
    # For Registered Vendors
    excl_value_registered: Decimal = Field(default=Decimal("0"))
    sales_tax_registered: Decimal = Field(default=Decimal("0"))
    
    # For Unregistered Vendors
    bill_amount_unregistered: Decimal = Field(default=Decimal("0"))
    sales_tax_unregistered: Decimal = Field(default=Decimal("0"))
    
    # WHST (Withholding Sales Tax)
    whst: Decimal = Field(default=Decimal("0"))
    
    # =========================================================================
    # CLASSIFICATION METADATA
    # =========================================================================
    classification_confidence: float = Field(default=0.9, ge=0.0, le=1.0)
    classification_reasoning: str = Field(default="")
    
    # =========================================================================
    # AIMS & PROJECT
    # =========================================================================
    aims_control_no: str = Field(default="")
    project: str = Field(default="0")  # Default "0" as seen in examples
    cost_centre: str = Field(default="670562")
    
    def get_effective_tax_rate(self) -> Decimal:
        """Get the tax rate for display"""
        rate = self.extracted.tax_rate
        # Handle 19.5% displayed as 20%
        if abs(float(rate) - 19.5) < 0.5:
            return Decimal("19.5")
        return rate


class CoveringSheetLine(BaseModel):
    """Single line item in the covering sheet - matches actual format"""
    
    aims_control_no: str
    description_of_services: str
    qty: int = Field(default=1)
    supplier_name: str
    supplier_address: str
    supplier_city: str
    supplier_province: str
    supplier_ntn: str
    supplier_pntn: str  # Provincial Tax Number / STRN
    sales_tax_inv_no: str
    sales_tax_inv_date: date
    tax_rate: Decimal
    
    # Registered Vendor Columns
    excl_value_registered: Optional[Decimal] = Field(default=None)
    sales_tax_registered: Optional[Decimal] = Field(default=None)
    
    # WHST
    whst: Optional[Decimal] = Field(default=None)
    
    # Unregistered Vendor Columns
    bill_amount_unregistered: Optional[Decimal] = Field(default=None)
    sales_tax_unregistered: Optional[Decimal] = Field(default=None)
    
    # Classification
    input_type: InputTaxStatus
    buyer_type: VendorRegistrationStatus
    purchase_nature: PurchaseNature
    
    # Cost Centre & Project
    bu_cost_centre: str = Field(default="670562")
    project: str = Field(default="0")


class CoveringSheet(BaseModel):
    """Complete covering sheet document - matches actual format"""
    
    # =========================================================================
    # HEADER INFORMATION
    # =========================================================================
    company_name: str = Field(default="Siemens Energy Pakistan Pvt Ltd")
    business_unit: str = Field(default="GT-GS")
    cost_centre_placeholder: str = Field(default="XXXXXX")
    
    # Revenue Board
    revenue_board: RevenueBoard
    
    # Sheet Identification
    covering_sheet_no: str  # Format: SE-XXXX
    sheet_date: date
    
    # Responsible Person
    responsible_person: str = Field(default="Athar Atif Qureshi")
    department: str = Field(default="Payables - GT-GS")
    
    # =========================================================================
    # LINE ITEMS
    # =========================================================================
    line_items: List[CoveringSheetLine]
    
    # =========================================================================
    # CALCULATED TOTALS
    # =========================================================================
    total_excl_value: Decimal = Field(default=Decimal("0"))
    total_sales_tax: Decimal = Field(default=Decimal("0"))
    
    def calculate_totals(self):
        """Calculate totals from line items"""
        self.total_excl_value = sum(
            (item.excl_value_registered or Decimal("0")) for item in self.line_items
        )
        self.total_sales_tax = sum(
            (item.sales_tax_registered or Decimal("0")) for item in self.line_items
        )


class ProcessingResult(BaseModel):
    """Result of processing a single invoice"""
    
    success: bool
    source_file: str
    classified_invoice: Optional[ClassifiedInvoice] = None
    error_message: Optional[str] = None
    processing_time_seconds: float = Field(default=0.0)


class BatchProcessingResult(BaseModel):
    """Result of processing multiple invoices"""
    
    total_invoices: int
    successful: int
    failed: int
    results: List[ProcessingResult]
    covering_sheets_generated: List[str] = Field(default_factory=list)


# =============================================================================
# REVENUE BOARD FULL NAMES (for PDF headers)
# =============================================================================
REVENUE_BOARD_FULL_NAMES = {
    RevenueBoard.FBR: "Federal Board of Revenue",
    RevenueBoard.SRB: "Sindh Revenue Board",
    RevenueBoard.PRA: "Punjab Revenue Authority",
    RevenueBoard.BRA: "Balochistan Revenue Authority",
    RevenueBoard.KPRA: "Khyber Pakhtunkhwa Revenue Authority",
}


def get_revenue_board_full_name(board: RevenueBoard) -> str:
    """Get full name of revenue board for display"""
    return REVENUE_BOARD_FULL_NAMES.get(board, board.value)
