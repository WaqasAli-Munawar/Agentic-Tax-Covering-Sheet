"""
Test Cases for Siemens Invoice Classification V2
Based on 12 real-world examples from Siemens Energy Pakistan

Run with: python test_classification_v2.py
"""
import sys
sys.path.insert(0, 'src')

from decimal import Decimal
from datetime import date

from schemas import RevenueBoard, InputTaxStatus, VendorRegistrationStatus, PurchaseNature
from tax_classifier import classify_invoice
from extraction_agent import create_demo_invoice, get_demo_scenarios, get_scenario_description


def test_srb_5_percent():
    """Test SRB 5% - Travel/Transaction Fees - Input NOT Taken"""
    invoice = create_demo_invoice("srb_5_travel")
    classified = classify_invoice(invoice, aims_control_no="17844951")
    
    assert classified.revenue_board == RevenueBoard.SRB, f"Expected SRB, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_NOT_TAKEN, f"Expected Input Not Taken, got {classified.input_tax_status}"
    assert classified.vendor_registration_status == VendorRegistrationStatus.REGISTERED, f"Expected Registered, got {classified.vendor_registration_status}"
    
    print("✓ SRB 5% - AEG Travel - Input NOT Taken (even though registered)")
    return True


def test_srb_8_percent():
    """Test SRB 8% - Transport/Rent-a-car - Input NOT Taken"""
    invoice = create_demo_invoice("srb_8_transport")
    classified = classify_invoice(invoice, aims_control_no="17842698")
    
    assert classified.revenue_board == RevenueBoard.SRB, f"Expected SRB, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_NOT_TAKEN, f"Expected Input Not Taken, got {classified.input_tax_status}"
    assert classified.vendor_registration_status == VendorRegistrationStatus.REGISTERED
    
    print("✓ SRB 8% - Pak Limousine - Input NOT Taken (even though registered)")
    return True


def test_srb_10_percent():
    """Test SRB 10% - Janitorial Services - Input NOT Taken"""
    invoice = create_demo_invoice("srb_10_janitorial")
    classified = classify_invoice(invoice, aims_control_no="17814052")
    
    assert classified.revenue_board == RevenueBoard.SRB, f"Expected SRB, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_NOT_TAKEN, f"Expected Input Not Taken, got {classified.input_tax_status}"
    assert classified.vendor_registration_status == VendorRegistrationStatus.REGISTERED
    
    print("✓ SRB 10% - Ishaq International - Input NOT Taken (even though registered)")
    return True


def test_srb_15_percent():
    """Test SRB 15% - Standard Services - Input Taken"""
    invoice = create_demo_invoice("srb_15_registered")
    classified = classify_invoice(invoice, aims_control_no="17844952")
    
    assert classified.revenue_board == RevenueBoard.SRB, f"Expected SRB, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_TAKEN, f"Expected Input Taken, got {classified.input_tax_status}"
    assert classified.vendor_registration_status == VendorRegistrationStatus.REGISTERED
    
    print("✓ SRB 15% - O.S. Services - Input Taken (registered vendor)")
    return True


def test_srb_195_percent():
    """Test SRB 19.5% - Telecom/Internet - Input Taken"""
    invoice = create_demo_invoice("srb_195_telecom")
    classified = classify_invoice(invoice, aims_control_no="21932443")
    
    assert classified.revenue_board == RevenueBoard.SRB, f"Expected SRB, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_TAKEN, f"Expected Input Taken, got {classified.input_tax_status}"
    
    print("✓ SRB 19.5% - Dreams Network - Input Taken (telecom rate)")
    return True


def test_fbr_15_percent():
    """Test FBR 15% - Federal Services - Input Taken"""
    invoice = create_demo_invoice("fbr_15_registered")
    classified = classify_invoice(invoice, aims_control_no="17813209")
    
    assert classified.revenue_board == RevenueBoard.FBR, f"Expected FBR, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_TAKEN, f"Expected Input Taken, got {classified.input_tax_status}"
    
    print("✓ FBR 15% - Pak Limousine (FST) - Input Taken")
    return True


def test_fbr_18_percent():
    """Test FBR 18% - Federal Supplies - Input Taken"""
    invoice = create_demo_invoice("fbr_18_registered")
    classified = classify_invoice(invoice, aims_control_no="17842620")
    
    assert classified.revenue_board == RevenueBoard.FBR, f"Expected FBR, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_TAKEN, f"Expected Input Taken, got {classified.input_tax_status}"
    
    print("✓ FBR 18% - Shaheen Traders - Input Taken (unique FBR rate)")
    return True


def test_fbr_25_percent():
    """Test FBR 25% - Federal Special - Input Taken"""
    invoice = create_demo_invoice("fbr_25_registered")
    classified = classify_invoice(invoice, aims_control_no="17771253")
    
    assert classified.revenue_board == RevenueBoard.FBR, f"Expected FBR, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_TAKEN, f"Expected Input Taken, got {classified.input_tax_status}"
    # Note: EXEMPTED on invoice is for WHT, not sales tax
    
    print("✓ FBR 25% - HAC & Sons - Input Taken (WHT exemption doesn't affect sales tax)")
    return True


def test_fbr_unregistered():
    """Test FBR - Unregistered Vendor - Input NOT Taken"""
    invoice = create_demo_invoice("fbr_unregistered")
    classified = classify_invoice(invoice, aims_control_no="17842619")
    
    # Unregistered vendor - should be Input Not Taken
    assert classified.input_tax_status == InputTaxStatus.INPUT_NOT_TAKEN, f"Expected Input Not Taken, got {classified.input_tax_status}"
    assert classified.vendor_registration_status == VendorRegistrationStatus.UNREGISTERED, f"Expected Unregistered, got {classified.vendor_registration_status}"
    
    # Check unregistered columns are populated
    assert classified.bill_amount_unregistered > 0, "Unregistered bill amount should be populated"
    assert classified.excl_value_registered == 0, "Registered value should be 0 for unregistered vendor"
    
    print("✓ FBR Unregistered - Climax Services - Input NOT Taken (no GST/STRN)")
    return True


def test_pra_16_percent():
    """Test PRA 16% - Punjab - Input Taken"""
    invoice = create_demo_invoice("pra_16_registered")
    classified = classify_invoice(invoice, aims_control_no="17840037")
    
    assert classified.revenue_board == RevenueBoard.PRA, f"Expected PRA, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_TAKEN, f"Expected Input Taken, got {classified.input_tax_status}"
    
    print("✓ PRA 16% - NEPCON - Input Taken (unique Punjab rate)")
    return True


def test_bra_15_percent():
    """Test BRA 15% - Balochistan - Input Taken"""
    invoice = create_demo_invoice("bra_15_registered")
    classified = classify_invoice(invoice, aims_control_no="17837906")
    
    assert classified.revenue_board == RevenueBoard.BRA, f"Expected BRA, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_TAKEN, f"Expected Input Taken, got {classified.input_tax_status}"
    
    print("✓ BRA 15% - Zain Electric (BRA marker) - Input Taken")
    return True


def test_kpra_15_percent():
    """Test KPRA 15% - KPK - Input Taken"""
    invoice = create_demo_invoice("kpra_15_registered")
    classified = classify_invoice(invoice, aims_control_no="17840038")
    
    assert classified.revenue_board == RevenueBoard.KPRA, f"Expected KPRA, got {classified.revenue_board}"
    assert classified.input_tax_status == InputTaxStatus.INPUT_TAKEN, f"Expected Input Taken, got {classified.input_tax_status}"
    
    print("✓ KPRA 15% - Zain Electric (KPRA marker) - Input Taken")
    return True


def test_same_vendor_different_boards():
    """Test same vendor can appear in different revenue boards"""
    # Zain Electric in BRA
    bra_invoice = create_demo_invoice("bra_15_registered")
    bra_classified = classify_invoice(bra_invoice)
    
    # Zain Electric in KPRA
    kpra_invoice = create_demo_invoice("kpra_15_registered")
    kpra_classified = classify_invoice(kpra_invoice)
    
    # Same vendor name
    assert bra_invoice.supplier_name == kpra_invoice.supplier_name
    
    # Different boards
    assert bra_classified.revenue_board == RevenueBoard.BRA
    assert kpra_classified.revenue_board == RevenueBoard.KPRA
    
    print("✓ Same vendor (Zain Electric) correctly classified to different boards based on markers")
    return True


def test_same_vendor_different_rates():
    """Test same vendor with different rates goes to different boards"""
    # Pak Limousine at 8% (SRB)
    srb_invoice = create_demo_invoice("srb_8_transport")
    srb_classified = classify_invoice(srb_invoice)
    
    # Pak Limousine at 15% (FBR)
    fbr_invoice = create_demo_invoice("fbr_15_registered")
    fbr_classified = classify_invoice(fbr_invoice)
    
    # Different boards based on rate/marker
    assert srb_classified.revenue_board == RevenueBoard.SRB
    assert fbr_classified.revenue_board == RevenueBoard.FBR
    
    # Different input status
    assert srb_classified.input_tax_status == InputTaxStatus.INPUT_NOT_TAKEN  # 8% SRB
    assert fbr_classified.input_tax_status == InputTaxStatus.INPUT_TAKEN      # 15% FBR
    
    print("✓ Same vendor (Pak Limousine) with different rates correctly classified")
    return True


def run_all_tests():
    """Run all test cases"""
    print("=" * 60)
    print("SIEMENS INVOICE CLASSIFICATION V2 - TEST SUITE")
    print("Based on 12 real-world examples")
    print("=" * 60)
    print()
    
    tests = [
        ("SRB 5% Travel", test_srb_5_percent),
        ("SRB 8% Transport", test_srb_8_percent),
        ("SRB 10% Janitorial", test_srb_10_percent),
        ("SRB 15% Standard", test_srb_15_percent),
        ("SRB 19.5% Telecom", test_srb_195_percent),
        ("FBR 15% Federal", test_fbr_15_percent),
        ("FBR 18% Federal", test_fbr_18_percent),
        ("FBR 25% Federal", test_fbr_25_percent),
        ("FBR Unregistered", test_fbr_unregistered),
        ("PRA 16% Punjab", test_pra_16_percent),
        ("BRA 15% Balochistan", test_bra_15_percent),
        ("KPRA 15% KPK", test_kpra_15_percent),
        ("Same Vendor Different Boards", test_same_vendor_different_boards),
        ("Same Vendor Different Rates", test_same_vendor_different_rates),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            test_func()
            passed += 1
        except AssertionError as e:
            print(f"✗ {name}: FAILED - {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {name}: ERROR - {e}")
            failed += 1
    
    print()
    print("=" * 60)
    print(f"RESULTS: {passed} passed, {failed} failed out of {len(tests)} tests")
    print("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
