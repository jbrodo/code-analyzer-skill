# Test gap analysis — app/

### TG1 — Invoice.total has no test for empty or negative lines · high · risk 3/3/1/2
- **Where:** `app/billing/invoice.py:9-10`

### TG2 — send_receipt failure path untested · medium · risk 2/2/1/1
- **Where:** `app/notify/mail.py:6-8`
