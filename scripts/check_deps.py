import sys
try:
    import reportlab
    print(f"reportlab {reportlab.Version}")
except Exception as e:
    print("reportlab NOT INSTALLED:", e)
try:
    import pypdf
    print(f"pypdf {pypdf.__version__}")
except Exception as e:
    print("pypdf NOT INSTALLED:", e)
try:
    import pdfplumber
    print(f"pdfplumber {pdfplumber.__version__}")
except Exception as e:
    print("pdfplumber NOT INSTALLED:", e)
