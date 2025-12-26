"""
PDF Covering Sheet Generator V2
Generates professional PDF covering sheets matching Siemens Energy Pakistan format
Based on real covering sheet examples (ICS-SE-XXXX series)
"""
from decimal import Decimal
from datetime import date
from pathlib import Path
from typing import List, Optional
from collections import defaultdict

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, 
    Spacer, PageBreak
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT

from schemas import (
    ClassifiedInvoice, CoveringSheet, CoveringSheetLine,
    RevenueBoard, InputTaxStatus, VendorRegistrationStatus, PurchaseNature,
    get_revenue_board_full_name
)


# =============================================================================
# STYLING CONSTANTS
# =============================================================================

# Colors (matching actual covering sheets)
HEADER_BG = colors.Color(0.85, 0.88, 0.95)  # Light blue-gray
SUBHEADER_BG = colors.Color(0.95, 0.95, 0.95)  # Light gray
TOTAL_BG = colors.Color(0.95, 0.95, 0.85)  # Light yellow
BORDER_COLOR = colors.Color(0.6, 0.6, 0.6)

# Column definitions matching actual covering sheet format
COLUMN_HEADERS = [
    "AIMS\nControl No.",
    "Description of\nServices",
    "Qty",
    "Supplier Name",
    "Supplier\nAddress",
    "Supplier\nCity",
    "Supplier\nProvince",
    "Supplier\nNTN",
    "Supplier\nPNTN",
    "Sales Tax\nInv. #",
    "Sales Tax\nInv. Date",
    "% rate",
    "Excl. Value\n(Registered)",
    "Sales Tax\n(Registered)",
    "WHST",
    "Bill Amount\n(UnRegistered)",
    "Sales Tax\n(UnRegistered)",
    "Input type",
    "Buyer type\n(Regd/UnRegd)",
    "Purchase\nNature",
    "BU Cost\nCentre #",
    "Project"
]

# Column widths in mm - optimized for landscape A4 (287mm usable)
# Total: 270mm to fit comfortably
COLUMN_WIDTHS = [
    12,   # AIMS Control No
    22,   # Description
    6,    # Qty
    22,   # Supplier Name
    16,   # Address
    11,   # City
    9,    # Province
    12,   # NTN
    14,   # PNTN
    14,   # Invoice #
    11,   # Invoice Date
    7,    # % rate
    14,   # Excl Value Reg
    13,   # Sales Tax Reg
    9,    # WHST
    14,   # Bill Amount UnReg
    13,   # Sales Tax UnReg
    11,   # Input type
    11,   # Buyer type
    10,   # Purchase Nature
    10,   # Cost Centre
    9,    # Project
]


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def truncate_text(text: str, max_length: int) -> str:
    """Truncate text with ellipsis if too long"""
    if not text:
        return ""
    if len(text) <= max_length:
        return text
    return text[:max_length-2] + ".."


def format_decimal(value: Optional[Decimal], show_dash: bool = True) -> str:
    """Format decimal for display"""
    if value is None or value == 0:
        return "-" if show_dash else ""
    return f"{value:,.0f}"


def format_date(d: date) -> str:
    """Format date as DD.MM.YYYY"""
    return d.strftime("%d.%m.%Y")


def create_styles():
    """Create paragraph styles for the PDF"""
    styles = getSampleStyleSheet()
    
    # Title style
    styles.add(ParagraphStyle(
        name='CoverTitle',
        parent=styles['Heading1'],
        fontSize=14,
        spaceAfter=4,
        alignment=TA_LEFT,
        fontName='Helvetica-Bold',
        textColor=colors.Color(0, 0.25, 0.5)  # Dark blue
    ))
    
    # Subtitle style
    styles.add(ParagraphStyle(
        name='CoverSubtitle',
        parent=styles['Normal'],
        fontSize=10,
        spaceAfter=2,
        alignment=TA_LEFT,
        fontName='Helvetica'
    ))
    
    # Revenue Board style (centered, bold)
    styles.add(ParagraphStyle(
        name='RevenueBoard',
        parent=styles['Normal'],
        fontSize=12,
        spaceAfter=4,
        spaceBefore=4,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold'
    ))
    
    # Table header style
    styles.add(ParagraphStyle(
        name='TableHeader',
        parent=styles['Normal'],
        fontSize=6,
        alignment=TA_CENTER,
        fontName='Helvetica-Bold',
        leading=7
    ))
    
    # Table cell style
    styles.add(ParagraphStyle(
        name='TableCell',
        parent=styles['Normal'],
        fontSize=6,
        alignment=TA_LEFT,
        fontName='Helvetica',
        leading=7
    ))
    
    # Footer style
    styles.add(ParagraphStyle(
        name='Footer',
        parent=styles['Normal'],
        fontSize=10,
        alignment=TA_LEFT,
        fontName='Helvetica-Bold'
    ))
    
    return styles


# =============================================================================
# COVERING SHEET CREATION
# =============================================================================

def create_covering_sheet_from_invoices(
    invoices: List[ClassifiedInvoice],
    revenue_board: RevenueBoard,
    sheet_number: str,
    sheet_date: date,
    responsible_person: str = "Athar Atif Qureshi"
) -> CoveringSheet:
    """
    Create a CoveringSheet from classified invoices.
    
    Args:
        invoices: List of classified invoices for this board
        revenue_board: The revenue board for this sheet
        sheet_number: Sheet number (e.g., "SE-0250")
        sheet_date: Date of the sheet
        responsible_person: Name of responsible person
    
    Returns:
        CoveringSheet object
    """
    line_items = []
    
    for inv in invoices:
        ext = inv.extracted
        
        # Determine PNTN to display
        pntn = ext.supplier_pntn or ext.supplier_strn or ext.supplier_gst_no or ""
        if not pntn and inv.vendor_registration_status == VendorRegistrationStatus.UNREGISTERED:
            pntn = "0"
        
        line = CoveringSheetLine(
            aims_control_no=inv.aims_control_no,
            description_of_services=ext.description,
            qty=ext.quantity,
            supplier_name=ext.supplier_name,
            supplier_address=ext.supplier_address or "",
            supplier_city=ext.supplier_city or "Karachi",
            supplier_province=ext.supplier_province or "Sindh",
            supplier_ntn=ext.supplier_ntn or "",
            supplier_pntn=pntn,
            sales_tax_inv_no=ext.invoice_number,
            sales_tax_inv_date=ext.invoice_date,
            tax_rate=ext.tax_rate,
            excl_value_registered=inv.excl_value_registered if inv.excl_value_registered > 0 else None,
            sales_tax_registered=inv.sales_tax_registered if inv.sales_tax_registered > 0 else None,
            whst=ext.whst_amount if ext.whst_amount else None,
            bill_amount_unregistered=inv.bill_amount_unregistered if inv.bill_amount_unregistered > 0 else None,
            sales_tax_unregistered=inv.sales_tax_unregistered if inv.sales_tax_unregistered > 0 else None,
            input_type=inv.input_tax_status,
            buyer_type=inv.vendor_registration_status,
            purchase_nature=inv.purchase_nature,
            bu_cost_centre=inv.cost_centre,
            project=inv.project
        )
        line_items.append(line)
    
    sheet = CoveringSheet(
        revenue_board=revenue_board,
        covering_sheet_no=sheet_number,
        sheet_date=sheet_date,
        responsible_person=responsible_person,
        line_items=line_items
    )
    sheet.calculate_totals()
    
    return sheet


def generate_covering_sheet_pdf(
    covering_sheet: CoveringSheet,
    output_path: str
) -> str:
    """
    Generate a PDF covering sheet.
    
    Args:
        covering_sheet: CoveringSheet object with all data
        output_path: Path for output PDF file
        
    Returns:
        Path to generated PDF
    """
    # Create document with minimal margins
    doc = SimpleDocTemplate(
        output_path,
        pagesize=landscape(A4),
        leftMargin=5*mm,
        rightMargin=5*mm,
        topMargin=8*mm,
        bottomMargin=8*mm
    )
    
    styles = create_styles()
    elements = []
    
    # =========================================================================
    # HEADER SECTION
    # =========================================================================
    
    # Company name
    elements.append(Paragraph(
        "<b>Siemens Energy Pakistan Pvt Ltd</b>",
        styles['CoverTitle']
    ))
    
    # Business Unit
    elements.append(Paragraph(
        f"BU : {covering_sheet.business_unit}",
        styles['CoverSubtitle']
    ))
    
    # Cost Centre placeholder
    elements.append(Paragraph(
        f"Cost Centre # {covering_sheet.cost_centre_placeholder}",
        styles['CoverSubtitle']
    ))
    
    elements.append(Spacer(1, 2*mm))
    
    # Revenue Board (centered, bold)
    board_name = get_revenue_board_full_name(covering_sheet.revenue_board)
    elements.append(Paragraph(
        f"<b>{board_name}</b>",
        styles['RevenueBoard']
    ))
    
    elements.append(Spacer(1, 2*mm))
    
    # Info row: Date | Services Invoices | Covering Sheet #
    info_data = [
        [
            Paragraph("Date", styles['CoverSubtitle']),
            "",
            Paragraph("Services Invoices", styles['CoverSubtitle']),
            "",
            Paragraph(f"<b>Covering Sheet # {covering_sheet.covering_sheet_no}</b>", styles['CoverSubtitle']),
        ],
        [
            "",
            "",
            "",
            "",
            Paragraph(format_date(covering_sheet.sheet_date), styles['CoverSubtitle']),
        ]
    ]
    
    info_table = Table(info_data, colWidths=[30*mm, 50*mm, 80*mm, 50*mm, 60*mm])
    info_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('ALIGN', (-1, 0), (-1, -1), 'RIGHT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(info_table)
    
    elements.append(Spacer(1, 3*mm))
    
    # =========================================================================
    # MAIN DATA TABLE
    # =========================================================================
    
    # Convert column widths from mm
    col_widths = [w * mm for w in COLUMN_WIDTHS]
    
    # Header row
    header_row = [Paragraph(h, styles['TableHeader']) for h in COLUMN_HEADERS]
    
    # Data rows
    data_rows = [header_row]
    
    for line in covering_sheet.line_items:
        # Format input type and buyer type for display
        input_type_display = "Input Taken" if line.input_type == InputTaxStatus.INPUT_TAKEN else "Input Not Taken"
        buyer_type_display = "Registered" if line.buyer_type == VendorRegistrationStatus.REGISTERED else "Un-Registered"
        nature_display = line.purchase_nature.value
        
        row = [
            truncate_text(line.aims_control_no, 12),
            truncate_text(line.description_of_services, 28),
            str(line.qty),
            truncate_text(line.supplier_name, 28),
            truncate_text(line.supplier_address, 22),
            truncate_text(line.supplier_city, 12),
            truncate_text(line.supplier_province, 10),
            truncate_text(line.supplier_ntn, 12),
            truncate_text(line.supplier_pntn, 16),
            truncate_text(line.sales_tax_inv_no, 16),
            format_date(line.sales_tax_inv_date),
            f"{line.tax_rate}%",
            format_decimal(line.excl_value_registered),
            format_decimal(line.sales_tax_registered),
            format_decimal(line.whst),
            format_decimal(line.bill_amount_unregistered),
            format_decimal(line.sales_tax_unregistered),
            input_type_display,
            buyer_type_display,
            nature_display,
            line.bu_cost_centre,
            truncate_text(line.project, 12)
        ]
        data_rows.append(row)
    
    # Totals row
    totals_row = [
        "", "", "", "", "", "", "", "", "", "", "", "",
        format_decimal(covering_sheet.total_excl_value),
        format_decimal(covering_sheet.total_sales_tax),
        "", "", "", "", "", "", "", ""
    ]
    data_rows.append(totals_row)
    
    # Create table
    table = Table(data_rows, colWidths=col_widths, repeatRows=1)
    
    # Table styling
    table_style = TableStyle([
        # Header styling
        ('BACKGROUND', (0, 0), (-1, 0), HEADER_BG),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 5.5),
        ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
        ('VALIGN', (0, 0), (-1, 0), 'MIDDLE'),
        
        # Data rows styling
        ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 1), (-1, -1), 5.5),
        ('ALIGN', (0, 1), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 1), (-1, -1), 'MIDDLE'),
        
        # Right-align numeric columns
        ('ALIGN', (2, 1), (2, -1), 'CENTER'),   # Qty
        ('ALIGN', (11, 1), (11, -1), 'CENTER'), # % rate
        ('ALIGN', (12, 1), (16, -1), 'RIGHT'),  # Amount columns
        
        # Totals row styling
        ('BACKGROUND', (0, -1), (-1, -1), TOTAL_BG),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        
        # Grid
        ('GRID', (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ('BOX', (0, 0), (-1, -1), 1, colors.black),
        
        # Padding
        ('TOPPADDING', (0, 0), (-1, -1), 1.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 1.5),
        ('LEFTPADDING', (0, 0), (-1, -1), 1.5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 1.5),
    ])
    
    # Alternate row colors for readability
    for i in range(1, len(data_rows) - 1):
        if i % 2 == 0:
            table_style.add('BACKGROUND', (0, i), (-1, i), SUBHEADER_BG)
    
    table.setStyle(table_style)
    elements.append(table)
    
    # =========================================================================
    # FOOTER SECTION
    # =========================================================================
    
    elements.append(Spacer(1, 8*mm))
    
    # Responsible Person
    footer_data = [
        [
            Paragraph("<b>Responsible Person</b>", styles['Footer']),
            Paragraph(covering_sheet.responsible_person, styles['Footer']),
        ],
        [
            "",
            Paragraph(covering_sheet.department, styles['CoverSubtitle']),
        ]
    ]
    
    footer_table = Table(footer_data, colWidths=[50*mm, 150*mm])
    footer_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    elements.append(footer_table)
    
    # Build PDF
    doc.build(elements)
    
    return output_path


# =============================================================================
# BATCH GENERATION
# =============================================================================

def generate_covering_sheets_from_invoices(
    classified_invoices: List[ClassifiedInvoice],
    output_dir: str,
    sheet_prefix: str = "SE",
    sheet_date: Optional[date] = None,
    responsible_person: str = "Athar Atif Qureshi",
    start_number: int = 1
) -> List[str]:
    """
    Generate covering sheet PDFs grouped by revenue board.
    
    Args:
        classified_invoices: List of classified invoices
        output_dir: Directory for output PDFs
        sheet_prefix: Prefix for sheet numbers (default "SE")
        sheet_date: Date for sheets (default today)
        responsible_person: Name of responsible person
        start_number: Starting sheet number
    
    Returns:
        List of generated PDF file paths
    """
    from tax_classifier import group_by_revenue_board
    
    # Create output directory
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Use today if no date provided
    if sheet_date is None:
        sheet_date = date.today()
    
    # Group by revenue board
    grouped = group_by_revenue_board(classified_invoices)
    
    generated_files = []
    sheet_num = start_number
    
    # Generate one PDF per revenue board
    for board, invoices in grouped.items():
        sheet_number = f"{sheet_prefix}-{sheet_num:04d}"
        
        # Create covering sheet
        covering_sheet = create_covering_sheet_from_invoices(
            invoices=invoices,
            revenue_board=board,
            sheet_number=sheet_number,
            sheet_date=sheet_date,
            responsible_person=responsible_person
        )
        
        # Generate PDF
        filename = f"CoveringSheet_{board.value}_{sheet_number}.pdf"
        filepath = output_path / filename
        
        generate_covering_sheet_pdf(covering_sheet, str(filepath))
        
        generated_files.append(str(filepath))
        print(f"✓ Generated: {filename} ({len(invoices)} invoices)")
        
        sheet_num += 1
    
    return generated_files


# =============================================================================
# SINGLE INVOICE SHEET GENERATION
# =============================================================================

def generate_single_invoice_sheet(
    invoice: ClassifiedInvoice,
    output_path: str,
    sheet_number: str = "SE-0001",
    sheet_date: Optional[date] = None,
    responsible_person: str = "Athar Atif Qureshi"
) -> str:
    """
    Generate a covering sheet PDF for a single invoice.
    
    Args:
        invoice: Classified invoice
        output_path: Full path for output PDF
        sheet_number: Sheet number
        sheet_date: Date for sheet (default today)
        responsible_person: Name of responsible person
    
    Returns:
        Path to generated PDF
    """
    if sheet_date is None:
        sheet_date = date.today()
    
    covering_sheet = create_covering_sheet_from_invoices(
        invoices=[invoice],
        revenue_board=invoice.revenue_board,
        sheet_number=sheet_number,
        sheet_date=sheet_date,
        responsible_person=responsible_person
    )
    
    return generate_covering_sheet_pdf(covering_sheet, output_path)
