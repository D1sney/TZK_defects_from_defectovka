
import fitz  # PyMuPDF
import cv2
import numpy as np
import tabula
import pandas as pd
import sqlite3

# Параметры
PDF_FILE = "done_defectovka.pdf"
DB_FILE = "defects.db"
TABLE_NAME = "defects"
DPI = 200  # для рендера страниц

# 1. Открываем PDF и рендерим страницы через PyMuPDF
doc = fitz.open(PDF_FILE)
images = []
for page in doc:
    pix = page.get_pixmap(dpi=DPI)
    # преобразуем в numpy массив RGB
    img = np.frombuffer(pix.samples, dtype=np.uint8)
    img = img.reshape(pix.height, pix.width, pix.n)
    if pix.n == 4:
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2RGB)
    else:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    images.append(img)

# Функция для детекции области таблицы на странице
def detect_table_bbox(img):
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    _, bw = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)
    horiz = cv2.morphologyEx(bw, cv2.MORPH_OPEN,
                             cv2.getStructuringElement(cv2.MORPH_RECT, (40,1)))
    vert = cv2.morphologyEx(bw, cv2.MORPH_OPEN,
                            cv2.getStructuringElement(cv2.MORPH_RECT, (1,40)))
    mask = cv2.bitwise_or(horiz, vert)
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    max_cnt = max(contours, key=cv2.contourArea)
    x, y, w, h = cv2.boundingRect(max_cnt)
    return x, y, x+w, y+h

# 2. Определяем области таблицы без дополнительных зависимостей
areas = []  # Tabula: [top, left, bottom, right]
pdf_w, pdf_h = doc[0].rect.width, doc[0].rect.height
for img in images:
    h_px, w_px = img.shape[:2]
    x1, y1, x2, y2 = detect_table_bbox(img)
    left = x1 / w_px * pdf_w
    top = y1 / h_px * pdf_h
    right = x2 / w_px * pdf_w
    bottom = y2 / h_px * pdf_h
    areas.append([top, left, bottom, right])

doc.close()

# 3. Извлечение таблиц через tabula по вычисленным областям
all_tables = []
for i, area in enumerate(areas, start=1):
    dfs = tabula.read_pdf(
        PDF_FILE,
        pages=i,
        multiple_tables=False,
        area=area,
        lattice=True,
        pandas_options={"header":0}
    )
    if dfs:
        all_tables.append(dfs[0])

# 4. Обработка и сохранение в SQLite
required_cols = [
    "Расположение",
    "Дефекты и (или) повреждения",
    "Категория опасности",
    "Причины возникновения дефектов и (или) повреждений",
    "Рекомендации и мероприятия по устранению дефектов и повреждений"
]
clean_dfs = []
for df in all_tables:
    df.columns = df.columns.str.replace(r"\n", " ", regex=True).str.strip()
    df = df.loc[:, ~df.columns.str.contains("Фото", na=False)]
    rename_map = {}
    for col in df.columns:
        for target in required_cols:
            if col.lower().startswith(target.split()[0].lower()):
                rename_map[col] = target
    df = df.rename(columns=rename_map)
    present = [c for c in required_cols if c in df.columns]
    if present:
        clean_dfs.append(df[present])

full_df = pd.concat(clean_dfs, ignore_index=True) if clean_dfs else pd.DataFrame(columns=required_cols)
conn = sqlite3.connect(DB_FILE)
full_df.to_sql(TABLE_NAME, conn, if_exists="replace", index=False)

df_all = pd.read_sql_query(f"SELECT * FROM {TABLE_NAME}", conn)
conn.close()

# 5. Вывод в терминал
print(df_all.to_string(index=False))
