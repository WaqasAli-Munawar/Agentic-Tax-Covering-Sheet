"""
Siemens Invoice Covering Sheet Automation V2
Streamlit Web Interface

Based on 12 real-world examples from Siemens Energy Pakistan
"""
import streamlit as st
import sys
from pathlib import Path
from datetime import date
from decimal import Decimal
import tempfile
import zipfile
import io

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from schemas import RevenueBoard, InputTaxStatus, VendorRegistrationStatus
from tax_classifier import classify_invoice, group_by_revenue_board, get_revenue_board_full_name
from covering_sheet_generator import generate_covering_sheets_from_invoices, generate_single_invoice_sheet
from extraction_agent import (
    create_demo_invoice, get_demo_scenarios, get_scenario_description,
    extract_invoice_openai
)

# =============================================================================
# PAGE CONFIG
# =============================================================================

st.set_page_config(
    page_title="Siemens Invoice Covering Sheet V2",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =============================================================================
# CUSTOM CSS
# =============================================================================

st.markdown("""
<style>
    .main-header {
        font-size: 2rem;
        font-weight: bold;
        color: #009999;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1rem;
        color: #666;
        margin-bottom: 2rem;
    }
    .metric-card {
        background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .board-srb { background-color: #e3f2fd; border-left: 4px solid #2196f3; padding: 0.5rem; }
    .board-fbr { background-color: #fff3e0; border-left: 4px solid #ff9800; padding: 0.5rem; }
    .board-pra { background-color: #f3e5f5; border-left: 4px solid #9c27b0; padding: 0.5rem; }
    .board-bra { background-color: #e8f5e9; border-left: 4px solid #4caf50; padding: 0.5rem; }
    .board-kpra { background-color: #fce4ec; border-left: 4px solid #e91e63; padding: 0.5rem; }
    .input-taken { color: #4caf50; font-weight: bold; }
    .input-not-taken { color: #f44336; font-weight: bold; }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        padding: 10px 20px;
        background-color: #f0f2f6;
    }
</style>
""", unsafe_allow_html=True)

# =============================================================================
# HEADER
# =============================================================================

st.markdown('<p class="main-header">📄 Siemens Invoice Covering Sheet Automation V2</p>', unsafe_allow_html=True)
st.markdown('<p class="sub-header">Based on Pakistan Tax Rules • FBR • SRB • PRA • BRA • KPRA</p>', unsafe_allow_html=True)

# =============================================================================
# SIDEBAR
# =============================================================================

with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/5/5f/Siemens-logo.svg/200px-Siemens-logo.svg.png", width=150)
    st.markdown("---")
    
    st.markdown("### 📋 Classification Rules")
    st.markdown("""
    **Unique Tax Rates:**
    - 16% → PRA (Punjab)
    - 18% → FBR (Federal)
    - 25% → FBR (Federal)
    - 19.5% → SRB (Telecom)
    
    **SRB Special Rates (No Input):**
    - 5% - Travel/Transaction
    - 8% - Transport/Logistics
    - 10% - Janitorial/Manpower
    
    **15% Rate:**
    - Check markers (KPRA/BRA/SRB)
    - Default to FBR
    """)
    
    st.markdown("---")
    st.markdown("### ℹ️ About V2")
    st.markdown("""
    Built from **12 real examples**:
    - AEG Travel (5% SRB)
    - Pak Limousine (8% SRB)
    - Ishaq International (10% SRB)
    - O.S. Services (15% SRB)
    - Dreams Network (19.5% SRB)
    - Shaheen Traders (18% FBR)
    - HAC & Sons (25% FBR)
    - Climax Services (Unregistered)
    - NEPCON (16% PRA)
    - Zain Electric (BRA/KPRA)
    """)

# =============================================================================
# MAIN TABS
# =============================================================================

tab1, tab2, tab3, tab4 = st.tabs([
    "🎯 Demo Mode", 
    "📤 Upload & Process",
    "📊 Classification Rules",
    "📚 Documentation"
])

# =============================================================================
# TAB 1: DEMO MODE
# =============================================================================

with tab1:
    st.markdown("### 🎯 Demo Mode - Test All Scenarios")
    st.markdown("Try all 12 real-world invoice scenarios without an API key.")
    
    col1, col2 = st.columns([1, 2])
    
    with col1:
        st.markdown("#### Select Scenario")
        
        # Group scenarios by board
        scenario_groups = {
            "SRB (Sindh)": ["srb_5_travel", "srb_8_transport", "srb_10_janitorial", "srb_15_registered", "srb_195_telecom"],
            "FBR (Federal)": ["fbr_15_registered", "fbr_18_registered", "fbr_25_registered", "fbr_unregistered"],
            "PRA (Punjab)": ["pra_16_registered"],
            "BRA (Balochistan)": ["bra_15_registered"],
            "KPRA (KPK)": ["kpra_15_registered"],
        }
        
        selected_group = st.selectbox("Revenue Board", list(scenario_groups.keys()))
        
        scenarios_in_group = scenario_groups[selected_group]
        scenario_labels = {s: get_scenario_description(s) for s in scenarios_in_group}
        
        selected_scenario = st.selectbox(
            "Invoice Type",
            scenarios_in_group,
            format_func=lambda x: scenario_labels[x]
        )
        
        if st.button("🔍 Process Demo Invoice", type="primary", use_container_width=True):
            # Create and classify
            invoice = create_demo_invoice(selected_scenario)
            classified = classify_invoice(invoice, aims_control_no=f"178{40001}")
            
            # Store in session
            st.session_state.demo_invoice = invoice
            st.session_state.demo_classified = classified
            st.session_state.demo_scenario = selected_scenario
    
    with col2:
        if 'demo_classified' in st.session_state:
            classified = st.session_state.demo_classified
            invoice = st.session_state.demo_invoice
            
            st.markdown("#### 📋 Classification Result")
            
            # Board badge
            board_class = f"board-{classified.revenue_board.value.lower()}"
            st.markdown(f'<div class="{board_class}">', unsafe_allow_html=True)
            
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                st.metric("Revenue Board", classified.revenue_board.value)
            with col_b:
                input_class = "input-taken" if classified.input_tax_status == InputTaxStatus.INPUT_TAKEN else "input-not-taken"
                st.metric("Input Tax", classified.input_tax_status.value)
            with col_c:
                st.metric("Vendor Status", classified.vendor_registration_status.value)
            
            st.markdown('</div>', unsafe_allow_html=True)
            
            # Invoice details
            st.markdown("#### 📄 Invoice Details")
            details_col1, details_col2 = st.columns(2)
            
            with details_col1:
                st.markdown(f"**Supplier:** {invoice.supplier_name}")
                st.markdown(f"**Invoice #:** {invoice.invoice_number}")
                st.markdown(f"**Date:** {invoice.invoice_date}")
                st.markdown(f"**NTN:** {invoice.supplier_ntn or 'N/A'}")
                st.markdown(f"**STRN/GST:** {invoice.supplier_strn or invoice.supplier_gst_no or 'N/A'}")
            
            with details_col2:
                st.markdown(f"**Base Amount:** PKR {invoice.base_amount:,.0f}")
                st.markdown(f"**Tax Rate:** {invoice.tax_rate}%")
                st.markdown(f"**Tax Amount:** PKR {invoice.tax_amount:,.0f}")
                st.markdown(f"**Total:** PKR {invoice.total_amount:,.0f}")
                st.markdown(f"**Project:** {classified.project}")
            
            # Classification reasoning
            st.markdown("#### 💡 Classification Reasoning")
            st.info(classified.classification_reasoning)
            
            # Generate PDF button
            st.markdown("#### 📥 Generate Covering Sheet")
            if st.button("📄 Generate PDF", use_container_width=True):
                output_dir = Path(tempfile.gettempdir()) / "siemens_v2_output"
                output_dir.mkdir(exist_ok=True)
                
                pdf_path = output_dir / f"CoveringSheet_{classified.revenue_board.value}_{invoice.invoice_number}.pdf"
                
                generate_single_invoice_sheet(
                    classified,
                    str(pdf_path),
                    sheet_number=f"SE-{classified.aims_control_no[-4:]}",
                    responsible_person="Athar Atif Qureshi"
                )
                
                with open(pdf_path, "rb") as f:
                    st.download_button(
                        "⬇️ Download Covering Sheet PDF",
                        f.read(),
                        file_name=pdf_path.name,
                        mime="application/pdf",
                        use_container_width=True
                    )

# =============================================================================
# TAB 2: UPLOAD & PROCESS
# =============================================================================

with tab2:
    st.markdown("### 📤 Upload & Process Invoices")
    
    # API Key
    api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        placeholder="sk-...",
        help="Required for AI extraction from uploaded PDFs"
    )
    
    if not api_key:
        st.warning("⚠️ Enter your OpenAI API key to process uploaded invoices. Or use **Demo Mode** tab.")
    
    # File upload
    uploaded_files = st.file_uploader(
        "Upload Invoice PDFs",
        type=["pdf", "png", "jpg", "jpeg"],
        accept_multiple_files=True,
        help="Upload one or more invoice files"
    )
    
    if uploaded_files and api_key:
        if st.button("🚀 Process Uploaded Invoices", type="primary"):
            progress = st.progress(0)
            status = st.empty()
            
            results = []
            
            for i, file in enumerate(uploaded_files):
                status.text(f"Processing {file.name}...")
                progress.progress((i + 1) / len(uploaded_files))
                
                # Save temp file
                temp_path = Path(tempfile.gettempdir()) / file.name
                with open(temp_path, "wb") as f:
                    f.write(file.read())
                
                # Extract
                invoice, error = extract_invoice_openai(str(temp_path), api_key)
                
                if invoice:
                    classified = classify_invoice(invoice, aims_control_no=f"178{50000+i}")
                    results.append({
                        "file": file.name,
                        "invoice": invoice,
                        "classified": classified,
                        "success": True
                    })
                else:
                    results.append({
                        "file": file.name,
                        "error": error,
                        "success": False
                    })
            
            status.text("✅ Processing complete!")
            st.session_state.upload_results = results
    
    # Show results
    if 'upload_results' in st.session_state:
        results = st.session_state.upload_results
        
        successful = [r for r in results if r['success']]
        failed = [r for r in results if not r['success']]
        
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total", len(results))
        with col2:
            st.metric("Successful", len(successful))
        with col3:
            st.metric("Failed", len(failed))
        
        # Show failed items with error messages
        if failed:
            st.markdown("#### ❌ Failed Extractions")
            for result in failed:
                st.error(f"**{result['file']}**: {result.get('error', 'Unknown error')}")
            
            st.markdown("""
            **Common causes:**
            - **Poppler not installed** - Required for PDF processing on Windows
            - **Invalid API key** - Check your OpenAI API key
            - **Image quality** - Ensure PDF is clear and readable
            """)
        
        if successful:
            st.markdown("#### 📊 Extracted Data - Review & Edit")
            st.warning("⚠️ **Please review the extracted data below and correct any errors before generating covering sheets.**")
            
            for idx, result in enumerate(successful):
                classified = result['classified']
                invoice = result['invoice']
                
                with st.expander(f"📄 {result['file']} → {classified.revenue_board.value} | {classified.input_tax_status.value}", expanded=True):
                    st.markdown("##### Extracted Values (Edit if needed)")
                    
                    col_a, col_b = st.columns(2)
                    
                    with col_a:
                        # Editable fields - Supplier Info
                        new_supplier = st.text_input("Supplier Name", value=invoice.supplier_name, key=f"supplier_{idx}")
                        new_ntn = st.text_input("NTN", value=invoice.supplier_ntn or "", key=f"ntn_{idx}")
                        new_strn = st.text_input("STRN/GST (important for registration!)", value=invoice.supplier_strn or invoice.supplier_gst_no or "", key=f"strn_{idx}")
                        new_city = st.text_input("City", value=invoice.supplier_city or "Karachi", key=f"city_{idx}")
                        new_province = st.selectbox("Province", ["Sindh", "Punjab", "Balochistan", "KPK", "Islamabad"], 
                                                    index=["Sindh", "Punjab", "Balochistan", "KPK", "Islamabad"].index(invoice.supplier_province) if invoice.supplier_province in ["Sindh", "Punjab", "Balochistan", "KPK", "Islamabad"] else 0,
                                                    key=f"province_{idx}")
                    
                    with col_b:
                        # Editable fields - Invoice Info
                        new_inv_no = st.text_input("Invoice Number", value=invoice.invoice_number, key=f"invno_{idx}")
                        new_base = st.number_input("Base Amount (excl. tax)", value=float(invoice.base_amount), key=f"base_{idx}")
                        new_tax_rate = st.number_input("Tax Rate %", value=float(invoice.tax_rate), key=f"rate_{idx}")
                        new_tax_amt = st.number_input("Tax Amount", value=float(invoice.tax_amount), key=f"taxamt_{idx}")
                        new_aims = st.text_input("AIMS Control No.", value=invoice.aims_control_no or classified.aims_control_no or "", key=f"aims_{idx}")
                        new_project = st.text_input("Project Code", value=classified.project or "", key=f"project_{idx}")
                    
                    # Update button
                    if st.button(f"🔄 Re-classify with edited values", key=f"update_{idx}"):
                        # Create a NEW invoice object with updated values
                        from schemas import ExtractedInvoice
                        
                        updated_invoice = ExtractedInvoice(
                            supplier_name=new_supplier,
                            supplier_address=invoice.supplier_address,
                            supplier_city=new_city,
                            supplier_province=new_province,
                            supplier_ntn=new_ntn,
                            supplier_strn=new_strn if new_strn else None,
                            supplier_gst_no=new_strn if new_strn else None,
                            supplier_pntn=new_strn if new_strn else None,  # Also set PNTN
                            invoice_number=new_inv_no,
                            invoice_date=invoice.invoice_date,
                            aims_control_no=new_aims,
                            description=invoice.description,
                            quantity=invoice.quantity,
                            base_amount=Decimal(str(new_base)),
                            tax_rate=Decimal(str(new_tax_rate)),
                            tax_amount=Decimal(str(new_tax_amt)),
                            total_amount=Decimal(str(new_base + new_tax_amt)),
                            invoice_header_text=invoice.invoice_header_text,
                            tax_type_label=invoice.tax_type_label,
                            invoice_prefix=invoice.invoice_prefix,
                            registration_prefix=invoice.registration_prefix,
                            detected_board_marker=invoice.detected_board_marker,
                            project_code=new_project,
                            is_exempted=invoice.is_exempted,
                            is_handwritten=invoice.is_handwritten,
                            source_file=invoice.source_file
                        )
                        
                        # Re-classify with the updated invoice
                        new_classified = classify_invoice(updated_invoice, aims_control_no=new_aims)
                        new_classified.project = new_project
                        
                        # Update session state
                        st.session_state.upload_results[idx]['classified'] = new_classified
                        st.session_state.upload_results[idx]['invoice'] = updated_invoice
                        
                        st.success(f"✅ Re-classified: **{new_classified.revenue_board.value}** | **{new_classified.input_tax_status.value}** | **{new_classified.vendor_registration_status.value}**")
                        st.rerun()
                    
                    # Show current classification
                    st.markdown("##### Current Classification")
                    class_col1, class_col2, class_col3 = st.columns(3)
                    with class_col1:
                        st.info(f"**Board:** {classified.revenue_board.value}")
                    with class_col2:
                        if classified.input_tax_status == InputTaxStatus.INPUT_TAKEN:
                            st.success(f"**Input:** {classified.input_tax_status.value}")
                        else:
                            st.error(f"**Input:** {classified.input_tax_status.value}")
                    with class_col3:
                        if classified.vendor_registration_status == VendorRegistrationStatus.REGISTERED:
                            st.success(f"**Status:** {classified.vendor_registration_status.value}")
                        else:
                            st.warning(f"**Status:** {classified.vendor_registration_status.value}")
            
            st.markdown("---")
            
            # Generate all PDFs
            if st.button("📦 Generate All Covering Sheets", type="primary", use_container_width=True):
                classified_invoices = [r['classified'] for r in successful]
                
                output_dir = Path(tempfile.gettempdir()) / "siemens_v2_batch"
                output_dir.mkdir(exist_ok=True)
                
                files = generate_covering_sheets_from_invoices(
                    classified_invoices,
                    str(output_dir),
                    sheet_prefix="SE"
                )
                
                st.success(f"✅ Generated {len(files)} covering sheet(s)")
                
                # Create ZIP
                zip_buffer = io.BytesIO()
                with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zf:
                    for f in files:
                        zf.write(f, Path(f).name)
                
                st.download_button(
                    "⬇️ Download All Covering Sheets (ZIP)",
                    zip_buffer.getvalue(),
                    file_name="covering_sheets.zip",
                    mime="application/zip",
                    use_container_width=True
                )

# =============================================================================
# TAB 3: CLASSIFICATION RULES
# =============================================================================

with tab3:
    st.markdown("### 📊 Pakistan Tax Classification Rules")
    
    st.markdown("#### Tax Rate → Revenue Board Mapping")
    
    rules_data = [
        ("5%", "SRB", "Travel/Tourism/Transaction Fees", "❌ Input NOT Taken", "Always"),
        ("8%", "SRB", "Transport/Logistics/Rent-a-car", "❌ Input NOT Taken", "Always"),
        ("10%", "SRB", "Janitorial/Manpower Services", "❌ Input NOT Taken", "Always"),
        ("13%", "SRB", "Legacy specific services", "❌ Input NOT Taken", "Always"),
        ("15%", "Multiple", "Standard rate - check markers", "✅ Input Taken", "If registered"),
        ("16%", "PRA", "Punjab standard rate", "✅ Input Taken", "If registered"),
        ("18%", "FBR", "Federal standard rate", "✅ Input Taken", "If registered"),
        ("19.5%", "SRB", "Telecom/Internet services", "✅ Input Taken", "If registered"),
        ("25%", "FBR", "Federal special rate", "✅ Input Taken", "If registered"),
    ]
    
    st.table({
        "Tax Rate": [r[0] for r in rules_data],
        "Board": [r[1] for r in rules_data],
        "Service Category": [r[2] for r in rules_data],
        "Input Tax": [r[3] for r in rules_data],
        "Condition": [r[4] for r in rules_data],
    })
    
    st.markdown("#### 15% Rate Detection Priority")
    st.markdown("""
    1. **Invoice Header** - "SALES TAX INVOICE - KPRA/BRA"
    2. **Invoice Number Prefix** - "S/KPRA/2025-010", "2025-BRA/53"
    3. **GST/STRN Prefix** - "S" = Sindh, "BRB" = Balochistan
    4. **Tax Type Label** - "SST" (Sindh), "FST" (Federal)
    5. **Default** - FBR if no markers found
    """)
    
    st.markdown("#### Unregistered Vendor Rules")
    st.markdown("""
    - **No GST/STRN** = Unregistered for Sales Tax
    - **Having only NTN** is NOT sufficient
    - **Unregistered vendors** → Always "Input Not Taken"
    - **Amounts go to** "Bill Amount (UnRegistered)" columns
    """)

# =============================================================================
# TAB 4: DOCUMENTATION
# =============================================================================

with tab4:
    st.markdown("### 📚 Documentation")
    
    st.markdown("#### Revenue Boards")
    
    boards = [
        ("FBR", "Federal Board of Revenue", "18%, 25%, 15%", "Federal government taxes"),
        ("SRB", "Sindh Revenue Board", "5%, 8%, 10%, 15%, 19.5%", "Sindh provincial taxes"),
        ("PRA", "Punjab Revenue Authority", "16%", "Punjab provincial taxes"),
        ("BRA", "Balochistan Revenue Authority", "15%", "Balochistan provincial taxes"),
        ("KPRA", "Khyber Pakhtunkhwa Revenue Authority", "15%", "KPK provincial taxes"),
    ]
    
    for code, name, rates, desc in boards:
        st.markdown(f"**{code}** - {name}")
        st.markdown(f"- Rates: {rates}")
        st.markdown(f"- {desc}")
        st.markdown("")
    
    st.markdown("#### Key Learnings from Real Examples")
    
    st.markdown("""
    1. **Same vendor can appear in different boards** based on invoice markers
    2. **SRB 5/8/10% rates** - Input NEVER taken even for registered vendors
    3. **"EXEMPTED" on invoice** refers to WHT exemption, NOT sales tax
    4. **Project codes** extracted from invoice descriptions
    5. **AIMS Control No.** is handwritten on invoices
    """)
    
    st.markdown("#### File Format")
    st.markdown("""
    The covering sheet format matches the actual Siemens format with 22 columns:
    - AIMS Control No., Description, Qty, Supplier Name, Address, City, Province
    - NTN, PNTN, Invoice #, Date, % Rate
    - Excl. Value (Registered), Sales Tax (Registered), WHST
    - Bill Amount (UnRegistered), Sales Tax (UnRegistered)
    - Input Type, Buyer Type, Purchase Nature, Cost Centre, Project
    """)

# =============================================================================
# FOOTER
# =============================================================================

st.markdown("---")
st.markdown(
    '<p style="text-align: center; color: #888;">Siemens Invoice Covering Sheet Automation V2 • '
    'Built with real Pakistan tax rules</p>',
    unsafe_allow_html=True
)