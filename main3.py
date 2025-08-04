import camelot
import pandas as pd
import sqlite3

# Файл с уже вырезанными страницами «дефектной ведомости»
PDF_FILE = "done_defectovka.pdf"
# Файл SQLite для сохранения данных
DB_FILE = "defects.db"
TABLE_NAME = "defects"

# 1. Считываем все таблицы из PDF без зависимости от Ghostscript (flavor="stream")
tables = camelot.read_pdf(
    PDF_FILE,
    pages="1-end",
    flavor="stream",
    strip_text="\n",
    edge_tol=500
)

# 2. Определяем список нужных столбцов (без столбца «Фото»)
required_cols = [
    "Расположение",
    "Дефекты и (или) повреждения",
    "Категория опасности",
    "Причины возникновения дефектов и (или) повреждений",
    "Рекомендации и мероприятия по устранению дефектов и повреждений"
]

clean_dfs = []
for table in tables:
    df = table.df.copy()
    # Первый ряд часто — заголовок таблицы
    df.columns = df.iloc[0].str.strip()
    df = df[1:].reset_index(drop=True)
    # Убираем пустые и ненужные колонки (например, «Фото»)
    df = df.loc[:, df.columns.notna()]
    df = df.loc[:, ~df.columns.str.contains("Фото", na=False)]

    # Переименовываем колонки под нужные
    rename_map = {}
    for col in df.columns:
        for target in required_cols:
            if col.lower().startswith(target.split()[0].lower()):
                rename_map[col] = target
    df = df.rename(columns=rename_map)
    # Оставляем только требуемые столбцы
    present = [c for c in required_cols if c in df.columns]
    if present:
        clean_dfs.append(df[present])

# 3. Объединяем все фреймы в один
if clean_dfs:
    full_df = pd.concat(clean_dfs, ignore_index=True)
else:
    full_df = pd.DataFrame(columns=required_cols)

# 4. Сохраняем в SQLite
conn = sqlite3.connect(DB_FILE)
full_df.to_sql(TABLE_NAME, conn, if_exists="replace", index=False)
conn.close()

print(f"Сохранено {len(full_df)} записей в таблицу '{TABLE_NAME}' базы {DB_FILE}")

# 5. Чтение данных из SQLite и вывод в терминал
conn = sqlite3.connect(DB_FILE)
df_all = pd.read_sql_query(f"SELECT * FROM {TABLE_NAME}", conn)
conn.close()

# Выводим таблицу целиком без индексов
print(df_all.to_string(index=False))
