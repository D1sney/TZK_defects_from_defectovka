import tabula
import pandas as pd
import sqlite3

# Файл с уже вырезанными страницами «дефектной ведомости»
PDF_FILE = "done_defectovka.pdf"
# Файл SQLite для сохранения данных
DB_FILE = "defects.db"
TABLE_NAME = "defects"

# 1. Считываем все таблицы из PDF
#    flavor="lattice" - если таблицы с чёткими линиями;
#    можно переключить на flavor="stream" для потокового разбора
tables = tabula.read_pdf(
    PDF_FILE,
    pages="all",
    multiple_tables=True,
    lattice=True
)

# 2. Определяем список нужных столбцов (без "Фото")
required_cols = [
    "Расположение",
    "Дефекты и (или) повреждения",
    "Категория опасности",
    "Причины возникновения дефектов и (или) повреждений",
    "Рекомендации и мероприятия по устранению дефектов и повреждений"
]

clean_dfs = []
for df in tables:
    # Обрезаем пробелы в названиях столбцов
    df.columns = [col.strip() for col in df.columns]
    # Убираем столбец Фото, если он есть
    df = df.loc[:, [c for c in df.columns if c != "Фото"]]
    # Пытаемся переименовать колонки в строгие имена
    rename_map = {}
    for col in df.columns:
        for target in required_cols:
            # по началу имени (может быть переносы строк)
            if col.startswith(target.split()[0]):
                rename_map[col] = target
    df = df.rename(columns=rename_map)
    # Оставляем только требуемые
    df = df[required_cols]
    clean_dfs.append(df)

# 3. Объединяем все фреймы в один
full_df = pd.concat(clean_dfs, ignore_index=True)

# 4. Сохраняем в SQLite
conn = sqlite3.connect(DB_FILE)
full_df.to_sql(TABLE_NAME, conn, if_exists="replace", index=False)
conn.close()

print(f"Сохранено {len(full_df)} записей в таблицу '{TABLE_NAME}' базы {DB_FILE}")
