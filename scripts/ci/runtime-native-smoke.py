"""Check native wheels against the same runtime image deployed by Compose."""
from io import BytesIO
import os
import ssl

from argon2 import PasswordHasher
from PIL import Image
from psycopg import pq

from app.receipt_pdf import generate_receipt_pdf_bytes, generate_receipt_png_bytes

assert os.getuid() == 10001
assert pq.__impl__ == "binary" and pq.version() >= 170000
assert ssl.create_default_context().cert_store_stats()["x509_ca"] > 0
hasher = PasswordHasher()
assert hasher.verify(hasher.hash("synthetic CI input"), "synthetic CI input")
order = {"status": "success", "order_code": "D04-ALPINE", "amount": 20000}
pdf = generate_receipt_pdf_bytes(order, username="Kiểm thử")
assert pdf and pdf.startswith(b"%PDF-") and b"%%EOF" in pdf[-32:]
png = generate_receipt_png_bytes(order, username="Kiểm thử")
assert png
with Image.open(BytesIO(png)) as image:
    assert image.format == "PNG"
    image.verify()
print("Non-root Python, psycopg binary, OpenSSL, Argon2, Roboto PDF and Pillow PNG PASS")
