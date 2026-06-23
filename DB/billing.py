import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO)


class BillingManager:
    """Manages invoice/billing records in the database."""
    
    def __init__(self, db_connection):
        """
        Initialize the BillingManager with a database connection.
        
        Args:
            db_connection: DBConnection instance
        """
        self.db = db_connection

    def create_billing_table(self):
        """Create the Billing table if it does not exist."""
        query = """
        CREATE TABLE IF NOT EXISTS Billing (
            InvoiceNo VARCHAR(30) PRIMARY KEY,
            Name VARCHAR(100) NOT NULL,
            InvoiceDate DATE DEFAULT (CURRENT_DATE),
            Amount FLOAT NOT NULL,
            Paid VARCHAR(3) DEFAULT 'NO',
            PaymentDate DATE
        )
        """
        try:
            self.db.cursor.execute(query)
            self.db.connection.commit()
            logging.info('Billing table created or already exists.')
        except Exception as e:
            logging.error(f'Failed to create Billing table: {e}')
            raise

    def create_invoice(self, invoice_no, name, amount, invoice_date=None):
        """
        Create a new invoice record in the Billing table.
        
        Args:
            invoice_no: Invoice number (unique identifier)
            name: Client/invoice name
            amount: Invoice amount
            invoice_date: Invoice date (defaults to today)
        
        Returns:
            True if successful, False otherwise
        """
        if not invoice_date:
            invoice_date = datetime.now().date()
        
        query = """
        INSERT INTO Billing (InvoiceNo, Name, InvoiceDate, Amount, Paid)
        VALUES (%s, %s, %s, %s, %s)
        """
        params = (invoice_no, name, invoice_date, amount, 'NO')
        
        try:
            self.db.cursor.execute(query, params)
            self.db.connection.commit()
            logging.info(f'Invoice {invoice_no} created successfully.')
            return True
        except Exception as e:
            logging.error(f'Failed to create invoice {invoice_no}: {e}')
            return False

    def read_invoice(self, invoice_no):
        """
        Retrieve a single invoice by invoice number.
        
        Args:
            invoice_no: Invoice number to search
        
        Returns:
            Invoice record as tuple or None if not found
        """
        query = "SELECT * FROM Billing WHERE InvoiceNo = %s"
        try:
            self.db.cursor.execute(query, (invoice_no,))
            result = self.db.cursor.fetchone()
            return result
        except Exception as e:
            logging.error(f'Failed to read invoice {invoice_no}: {e}')
            return None

    def read_all_invoices(self):
        """
        Retrieve all invoices from the Billing table.
        
        Returns:
            List of invoice records
        """
        query = "SELECT * FROM Billing ORDER BY InvoiceDate DESC"
        try:
            self.db.cursor.execute(query)
            return self.db.cursor.fetchall()
        except Exception as e:
            logging.error(f'Failed to read all invoices: {e}')
            return []

    def read_invoices_by_name(self, name):
        """
        Retrieve invoices by client/invoice name.
        
        Args:
            name: Client/invoice name to search
        
        Returns:
            List of matching invoice records
        """
        query = "SELECT * FROM Billing WHERE Name LIKE %s ORDER BY InvoiceDate DESC"
        try:
            self.db.cursor.execute(query, (f'%{name}%',))
            return self.db.cursor.fetchall()
        except Exception as e:
            logging.error(f'Failed to read invoices by name {name}: {e}')
            return []

    def read_unpaid_invoices(self):
        """
        Retrieve all unpaid invoices.
        
        Returns:
            List of unpaid invoice records
        """
        query = "SELECT * FROM Billing WHERE Paid = 'NO' ORDER BY InvoiceDate DESC"
        try:
            self.db.cursor.execute(query)
            return self.db.cursor.fetchall()
        except Exception as e:
            logging.error(f'Failed to read unpaid invoices: {e}')
            return []

    def update_invoice(self, invoice_no, name=None, amount=None, paid=None, payment_date=None):
        """
        Update an existing invoice record.
        
        Args:
            invoice_no: Invoice number to update
            name: New name (optional)
            amount: New amount (optional)
            paid: Payment status 'YES' or 'NO' (optional)
            payment_date: Payment date (optional)
        
        Returns:
            True if successful, False otherwise
        """
        updates = []
        params = []
        
        if name is not None:
            updates.append("Name = %s")
            params.append(name)
        if amount is not None:
            updates.append("Amount = %s")
            params.append(amount)
        if paid is not None:
            updates.append("Paid = %s")
            params.append(paid)
        if payment_date is not None:
            updates.append("PaymentDate = %s")
            params.append(payment_date)
        
        if not updates:
            logging.warning(f'No updates provided for invoice {invoice_no}')
            return False
        
        query = f"UPDATE Billing SET {', '.join(updates)} WHERE InvoiceNo = %s"
        params.append(invoice_no)
        
        try:
            self.db.cursor.execute(query, tuple(params))
            self.db.connection.commit()
            logging.info(f'Invoice {invoice_no} updated successfully.')
            return True
        except Exception as e:
            logging.error(f'Failed to update invoice {invoice_no}: {e}')
            return False

    def mark_as_paid(self, invoice_no, payment_date=None):
        """
        Mark an invoice as paid.
        
        Args:
            invoice_no: Invoice number to mark as paid
            payment_date: Payment date (defaults to today)
        
        Returns:
            True if successful, False otherwise
        """
        if not payment_date:
            payment_date = datetime.now().date()
        
        return self.update_invoice(
            invoice_no,
            paid='YES',
            payment_date=payment_date
        )

    def mark_as_unpaid(self, invoice_no):
        """
        Mark an invoice as unpaid.
        
        Args:
            invoice_no: Invoice number to mark as unpaid
        
        Returns:
            True if successful, False otherwise
        """
        return self.update_invoice(
            invoice_no,
            paid='NO',
            payment_date=None
        )

    def delete_invoice(self, invoice_no):
        """
        Delete an invoice record.
        
        Args:
            invoice_no: Invoice number to delete
        
        Returns:
            True if successful, False otherwise
        """
        query = "DELETE FROM Billing WHERE InvoiceNo = %s"
        try:
            self.db.cursor.execute(query, (invoice_no,))
            self.db.connection.commit()
            logging.info(f'Invoice {invoice_no} deleted successfully.')
            return True
        except Exception as e:
            logging.error(f'Failed to delete invoice {invoice_no}: {e}')
            return False

    def get_invoice_count(self):
        """
        Get total number of invoices.
        
        Returns:
            Total invoice count
        """
        query = "SELECT COUNT(*) FROM Billing"
        try:
            self.db.cursor.execute(query)
            result = self.db.cursor.fetchone()
            return result[0] if result else 0
        except Exception as e:
            logging.error(f'Failed to get invoice count: {e}')
            return 0

    def get_total_amount(self):
        """
        Get total amount of all invoices.
        
        Returns:
            Sum of all invoice amounts
        """
        query = "SELECT SUM(Amount) FROM Billing"
        try:
            self.db.cursor.execute(query)
            result = self.db.cursor.fetchone()
            return result[0] if result and result[0] else 0.0
        except Exception as e:
            logging.error(f'Failed to get total amount: {e}')
            return 0.0

    def get_unpaid_amount(self):
        """
        Get total amount of unpaid invoices.
        
        Returns:
            Sum of unpaid invoice amounts
        """
        query = "SELECT SUM(Amount) FROM Billing WHERE Paid = 'NO'"
        try:
            self.db.cursor.execute(query)
            result = self.db.cursor.fetchone()
            return result[0] if result and result[0] else 0.0
        except Exception as e:
            logging.error(f'Failed to get unpaid amount: {e}')
            return 0.0

    def get_paid_amount(self):
        """
        Get total amount of paid invoices.
        
        Returns:
            Sum of paid invoice amounts
        """
        query = "SELECT SUM(Amount) FROM Billing WHERE Paid = 'YES'"
        try:
            self.db.cursor.execute(query)
            result = self.db.cursor.fetchone()
            return result[0] if result and result[0] else 0.0
        except Exception as e:
            logging.error(f'Failed to get paid amount: {e}')
            return 0.0
