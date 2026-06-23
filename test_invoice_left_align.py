from INVOICE.main import InvoiceManager, DEFAULT_SIGNATURE_PATH, DEFAULT_LOGO_PATH, build_signature_placeholder, build_logo_placeholder

# Bypass DBConnection by creating instance without __init__
manager = InvoiceManager.__new__(InvoiceManager)

client = {'name': 'Test Client', 'address': '123 Test St', 'email': 'test@example.com', 'phone': '9999999999'}
services = [{'description': 'Consulting', 'cost': 150.0}, {'description': 'Development', 'cost': 300.0}]

# Ensure placeholders exist
build_signature_placeholder(DEFAULT_SIGNATURE_PATH)
build_logo_placeholder(DEFAULT_LOGO_PATH)

image_path, pdf_path = manager.create_invoice_image(client, services, 'TEST-LEFT', logo_path=DEFAULT_LOGO_PATH, signature_path=DEFAULT_SIGNATURE_PATH, output_dir='INVOICE/output_test')
print('Generated:', image_path, pdf_path)
