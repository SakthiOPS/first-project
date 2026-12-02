export type Role = "admin" | "inspector" | "cashier";

export interface User {
  id: number;
  username: string;
  first_name: string;
  last_name: string;
  full_name: string;
  role: Role;
  phone: string;
  avatar: string | null;
  must_change_password: boolean;
  can_apply_discount: boolean;
  max_discount_percent: string;
  can_process_returns: boolean;
  can_record_credit_payments: boolean;
  last_login: string | null;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Category {
  id: number;
  code: string | null;
  name: string;
  description: string;
  image: string | null;
  shortcut_key: string | null;
  display_order: number;
  is_active: boolean;
  product_count: number;
}

export interface Brand {
  id: number;
  code: string | null;
  name: string;
  is_active: boolean;
}

export interface Product {
  id: number;
  sku: string | null;
  name: string;
  brand_name: string | null;
  category_name: string;
  barcode: string | null;
  unit: string;
  pack_size: string;
  selling_price: string;
  tax_rate: string;
  current_stock: string;
  min_stock: string;
  stock_status: "ok" | "low" | "out";
  is_active: boolean;
  is_demo: boolean;
}

export interface Subcategory {
  id: number;
  category: number;
  category_name: string;
  name: string;
  is_active: boolean;
}

export interface Supplier {
  id: number;
  name: string;
  is_active: boolean;
}

export interface ProductFull extends Product {
  brand: number | null;
  category: number;
  subcategory: number | null;
  subcategory_name: string | null;
  image: string | null;
  supplier: number | null;
  purchase_price: string;
  expiry_date: string | null;
  batch_number: string;
  offer_eligible: boolean;
  is_archived: boolean;
}

export interface StoreSettings {
  store_name: string; tagline: string; address: string; phone: string; email: string; gstin: string;
  currency_symbol: string; invoice_prefix: string; walk_in_customer_name: string; default_gst_rate: string;
  allow_negative_stock: boolean; scan_debounce_ms: number; default_receipt_format: "a4" | "80mm" | "58mm";
  thermal_printer_name: string; printer_host: string; printer_port: number; prices_include_tax: boolean;
  round_off_to_rupee: boolean; return_window_days: number; thank_you_text: string; invoice_banner: string | null;
}

export interface Customer {
  id: number; code: string; name: string; phone: string | null; email: string; address: string;
  credit_eligible: boolean; credit_limit: string; outstanding_balance: string; available_credit: string; is_active: boolean;
}

export interface BillLine {
  key: number; product_id: number; product_code: string; name: string; brand_name: string; quantity: string;
  unit_price: string; tax_rate: string; gross_amount: string; discount_amount: string; discount_label: string;
  taxable_amount: string; tax_amount: string; line_total: string; stock_available: string; stock_ok: boolean;
}

export interface Bill {
  lines: BillLine[]; subtotal: string; discount_total: string; taxable_amount: string; tax_total: string;
  round_off: string; grand_total: string; total_items: number; total_quantity: string; savings: string;
  offers_applied: string[]; offers_needing_authorization: string[]; stock_ok: boolean;
  tax_summary: { rate: string; taxable: string; tax: string }[];
}

export interface InvoiceItem {
  id: number; product: number; product_code: string; product_name: string; unit: string; quantity: string;
  unit_price: string; tax_rate: string; gross_amount: string; discount_amount: string; discount_label: string;
  taxable_amount: string; tax_amount: string; line_total: string; returned_quantity: string;
}

export interface InvoiceListRow {
  id: number; invoice_number: string; created_at: string; business_date: string; cashier_name: string;
  customer: number | null; customer_name: string; customer_code: string; grand_total: string; discount_total: string;
  amount_due: string; payment_method: string; total_items: number;
}

export interface Invoice extends InvoiceListRow {
  customer_phone: string; subtotal: string; taxable_amount: string; tax_total: string; round_off: string;
  prices_include_tax: boolean; total_quantity: string; amount_received: string; change_due: string; amount_paid: string;
  notes: string; items: InvoiceItem[]; payments: { id: number; method: string; amount: string }[]; return_numbers: string[];
}

export type Row = Record<string, string | number | null>;
