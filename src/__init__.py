"""
Siemens Invoice Covering Sheet Automation V2
Based on real-world Pakistan tax invoice examples
"""

from .schemas import (
    RevenueBoard,
    InputTaxStatus,
    PurchaseNature,
    VendorRegistrationStatus,
    ExtractedInvoice,
    ClassifiedInvoice,
    CoveringSheetLine,
    CoveringSheet,
    ProcessingResult,
    BatchProcessingResult,
    get_revenue_board_full_name,
)

from .tax_classifier import (
    classify_invoice,
    classify_invoices,
    group_by_revenue_board,
    detect_revenue_board,
    determine_vendor_registration,
    determine_input_tax_status,
    get_revenue_board_full_name,
)

from .covering_sheet_generator import (
    generate_covering_sheet_pdf,
    generate_covering_sheets_from_invoices,
    generate_single_invoice_sheet,
    create_covering_sheet_from_invoices,
)

from .extraction_agent import (
    extract_invoice_openai,
    create_demo_invoice,
    get_demo_scenarios,
    get_scenario_description,
)

__version__ = "2.0.0"
__all__ = [
    # Enums
    "RevenueBoard",
    "InputTaxStatus", 
    "PurchaseNature",
    "VendorRegistrationStatus",
    # Data Models
    "ExtractedInvoice",
    "ClassifiedInvoice",
    "CoveringSheetLine",
    "CoveringSheet",
    "ProcessingResult",
    "BatchProcessingResult",
    # Classification
    "classify_invoice",
    "classify_invoices",
    "group_by_revenue_board",
    "detect_revenue_board",
    "determine_vendor_registration",
    "determine_input_tax_status",
    # PDF Generation
    "generate_covering_sheet_pdf",
    "generate_covering_sheets_from_invoices",
    "generate_single_invoice_sheet",
    "create_covering_sheet_from_invoices",
    # Extraction
    "extract_invoice_openai",
    "create_demo_invoice",
    "get_demo_scenarios",
    "get_scenario_description",
    # Helpers
    "get_revenue_board_full_name",
]
