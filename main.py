import fitz
from pdf2image import convert_from_path
from PyPDF2 import PdfReader, PdfWriter
import camelot

PDF_PATH = "first_tzk.pdf"
OCR_LANG = "rus"

# 1. Определяем, нужно ли OCR
doc = fitz.open(PDF_PATH)
defect_pages = []
for i in range(len(doc)):
    text = doc[i].get_text().lower()
    if "ведомость дефектов" in text:
        defect_pages.append(i)

# 2. Если не нашли ни одной страницы — пробуем OCR
if not defect_pages:
    print('not defect_pages')
    # images = convert_from_path(PDF_PATH, dpi=200)
    # for i, img in enumerate(images):
    #     text = pytesseract.image_to_string(img, lang=OCR_LANG).lower()
    #     if "ведомость дефектов" in text:
    #         defect_pages.append(i)

print("Найдены страницы (0-based):", defect_pages)

# 3. Вырезаем их в новый PDF
reader = PdfReader(PDF_PATH)
writer = PdfWriter()
for idx in defect_pages:
    writer.add_page(reader.pages[idx])
writer.write(open("defects_only.pdf", "wb"))

# 4. Парсим таблицы (если они есть)
tables = camelot.read_pdf("defects_only.pdf", pages="1-end", flavor="lattice")
for table in tables:
    df = table.df
    df.to_csv(f"defects_table_page{table.page}.csv", index=False)
    print(f"Сохранено defects_table_page{table.page}.csv")
