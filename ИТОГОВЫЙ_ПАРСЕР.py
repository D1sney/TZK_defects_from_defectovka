import fitz
import pandas as pd
import sqlite3
import re
from collections import defaultdict

def extract_by_text_method(pdf_path):
    """Исходный текстовый метод - хорош для общего баланса"""
    doc = fitz.open(pdf_path)
    full_text = ""
    for page in doc:
        full_text += page.get_text() + "\n"
    doc.close()
    
    lines = [line.strip() for line in full_text.split('\n') if line.strip()]
    record_positions = [i for i, line in enumerate(lines) if re.match(r'^\d+\.$', line)]
    
    records = []
    for idx in range(len(record_positions)):
        start_pos = record_positions[idx]
        end_pos = record_positions[idx + 1] if idx + 1 < len(record_positions) else len(lines)
        record_lines = lines[start_pos:end_pos]
        
        record = {
            'Расположение': '',
            'Дефекты и (или) повреждения': '',
            'Категория опасности': '',
            'Причины возникновения дефектов и (или) повреждений': '',
            'Рекомендации и мероприятия по устранению дефектов и повреждений': ''
        }
        
        # Собираем части для каждого поля
        location_parts = []
        defect_parts = []
        cause_parts = []
        rec_parts = []
        
        for i, line in enumerate(record_lines[1:], 1):
            line_lower = line.lower()
            
            # Расположение - ключевые слова в начале записи
            if i <= 10 and any(kw in line_lower for kw in [
                'колонны', 'стены', 'перегородки', 'лестничные', 'лоджии', 
                'система', 'уровне', 'этаж', 'подъезд', 'каркас', 'марши'
            ]):
                location_parts.append(line)
            
            # Дефекты
            elif any(kw in line_lower for kw in [
                'трещины', 'повреждение', 'разрушение', 'деформация', 
                'обрушение', 'коррозия', 'сколы'
            ]):
                defect_parts.append(line)
            
            # Категория опасности
            elif re.match(r'^[АБВГ]$', line.strip()):
                record['Категория опасности'] = line.strip()
            
            # Причины
            elif any(kw in line_lower for kw in [
                'динамическое', 'воздействие', 'эксплуатация', 'износ'
            ]):
                cause_parts.append(line)
            
            # Рекомендации
            elif any(kw in line_lower for kw in [
                'выполнить', 'мероприятия', 'усиление', 'ремонт', 
                'демонтаж', 'проект', 'восстановление', 'замен'
            ]):
                rec_parts.append(line)
        
        # Собираем поля
        record['Расположение'] = ' '.join(location_parts[:4]).strip()
        record['Дефекты и (или) повреждения'] = ' '.join(defect_parts[:4]).strip()
        record['Причины возникновения дефектов и (или) повреждений'] = ' '.join(cause_parts[:3]).strip()
        record['Рекомендации и мероприятия по устранению дефектов и повреждений'] = ' '.join(rec_parts[:8]).strip()
        
        records.append(record)
    
    return records

def extract_categories_and_recommendations(pdf_path):
    """Специальный метод для извлечения категорий и рекомендаций"""
    
    import tabula
    
    try:
        # Извлекаем все таблицы со всех страниц
        all_dfs = tabula.read_pdf(
            pdf_path,
            pages='all',
            multiple_tables=True,
            lattice=True,
            pandas_options={"header": None}
        )
        
        categories = []
        recommendations = []
        
        for df in all_dfs:
            for i, row in df.iterrows():
                row_text = ' '.join([str(cell) for cell in row if pd.notna(cell)])
                
                # Ищем категории опасности
                for cell in row:
                    if pd.notna(cell) and str(cell).strip() in ['А', 'Б', 'В', 'Г']:
                        categories.append(str(cell).strip())
                
                # Ищем рекомендации
                if any(kw in row_text.lower() for kw in ['выполнить', 'мероприятия', 'проект', 'ремонт']):
                    recommendations.append(row_text[:200])  # ограничиваем длину
        
        return categories, recommendations
    
    except Exception as e:
        print(f"Ошибка извлечения дополнительных данных: {e}")
        return [], []

def merge_results(text_records, categories, recommendations):
    """Объединяем результаты разных методов"""
    
    # Используем текстовые записи как основу
    final_records = []
    
    for i, record in enumerate(text_records):
        merged_record = record.copy()
        
        # Дополняем категорию, если она пустая
        if not merged_record['Категория опасности'] and i < len(categories):
            merged_record['Категория опасности'] = categories[i]
        
        # Дополняем рекомендации, если они короткие
        if len(merged_record['Рекомендации и мероприятия по устранению дефектов и повреждений']) < 50:
            if i < len(recommendations):
                merged_record['Рекомендации и мероприятия по устранению дефектов и повреждений'] = recommendations[i]
        
        final_records.append(merged_record)
    
    return final_records

def enhance_with_smart_text_analysis(records, pdf_path):
    """Дополнительное улучшение через анализ полного текста"""
    
    doc = fitz.open(pdf_path)
    full_text = ""
    for page in doc:
        full_text += page.get_text() + "\n"
    doc.close()
    
    # Ищем все категории в тексте
    all_categories = re.findall(r'\b([АБВГ])\b', full_text)
    
    # Ищем все фрагменты с рекомендациями
    recommendation_fragments = []
    lines = full_text.split('\n')
    for line in lines:
        if any(kw in line.lower() for kw in ['выполнить', 'мероприятия', 'проект', 'ремонт', 'усиление']):
            if len(line.strip()) > 20:  # достаточно длинные строки
                recommendation_fragments.append(line.strip())
    
    # Дополняем записи
    for i, record in enumerate(records):
        # Дополняем категорию
        if not record['Категория опасности'] and i < len(all_categories):
            record['Категория опасности'] = all_categories[i]
        
        # Дополняем рекомендации
        current_rec = record['Рекомендации и мероприятия по устранению дефектов и повреждений']
        if len(current_rec) < 100 and i < len(recommendation_fragments):
            if current_rec:
                record['Рекомендации и мероприятия по устранению дефектов и повреждений'] = current_rec + ' ' + recommendation_fragments[i]
            else:
                record['Рекомендации и мероприятия по устранению дефектов и повреждений'] = recommendation_fragments[i]
    
    return records

def main():
    pdf_path = "done_defectovka.pdf"
    
    print("🚀 ГИБРИДНЫЙ ПАРСЕР - ОБЪЕДИНЕНИЕ ЛУЧШИХ МЕТОДОВ")
    print("=" * 60)
    
    # ШАГ 1: Основное извлечение текстовым методом
    print("Шаг 1: Извлечение основных данных текстовым методом...")
    text_records = extract_by_text_method(pdf_path)
    print(f"✓ Получено {len(text_records)} записей")
    
    # ШАГ 2: Дополнительное извлечение категорий и рекомендаций
    print("Шаг 2: Дополнительное извлечение категорий и рекомендаций...")
    categories, recommendations = extract_categories_and_recommendations(pdf_path)
    print(f"✓ Найдено {len(categories)} категорий, {len(recommendations)} рекомендаций")
    
    # ШАГ 3: Объединение результатов
    print("Шаг 3: Объединение результатов...")
    merged_records = merge_results(text_records, categories, recommendations)
    
    # ШАГ 4: Дополнительное улучшение
    print("Шаг 4: Интеллектуальное дополнение данных...")
    final_records = enhance_with_smart_text_analysis(merged_records, pdf_path)
    
    # СОХРАНЕНИЕ И АНАЛИЗ
    df = pd.DataFrame(final_records)
    conn = sqlite3.connect("defects_hybrid.db")
    df.to_sql("defects", conn, if_exists="replace", index=False)
    conn.close()
    
    print(f"\n🎉 ИТОГОВЫЕ РЕЗУЛЬТАТЫ:")
    print(f"✓ Обработано {len(final_records)} записей")
    print("✓ Данные сохранены в defects_hybrid.db")
    
    # Статистика
    print(f"\n📊 Статистика заполненности полей:")
    for col in df.columns:
        filled = len(df[df[col] != ''])
        print(f"   {col}: {filled}/{len(df)} ({filled/len(df)*100:.1f}%)")
    
    # Примеры лучших записей
    print(f"\n📋 Примеры записей:")
    for i in range(min(3, len(final_records))):
        print(f"\n--- ЗАПИСЬ {i+1} ---")
        record = final_records[i]
        for key, value in record.items():
            if value:
                display_value = value[:70] + "..." if len(value) > 70 else value
                print(f"✓ {key}:")
                print(f"   {display_value}")
    
    # Сравнение с исходным методом
    try:
        conn_old = sqlite3.connect("defects.db")
        df_old = pd.read_sql_query("SELECT * FROM defects", conn_old)
        conn_old.close()
        
        print(f"\n🔄 СРАВНЕНИЕ С ИСХОДНЫМ МЕТОДОМ:")
        print(f"   Исходный: {len(df_old)} записей")
        print(f"   Гибридный: {len(df)} записей")
        
        print(f"\n   Улучшения заполненности:")
        for col in df.columns:
            old_filled = len(df_old[df_old[col] != '']) if col in df_old.columns else 0
            new_filled = len(df[df[col] != ''])
            old_pct = (old_filled/len(df_old)*100) if len(df_old) > 0 else 0
            new_pct = (new_filled/len(df)*100) if len(df) > 0 else 0
            
            if new_pct > old_pct:
                print(f"   ⬆️ {col}: {old_pct:.1f}% → {new_pct:.1f}% (+{new_pct-old_pct:.1f}%)")
            elif new_pct == old_pct:
                print(f"   ➡️ {col}: {new_pct:.1f}% (без изменений)")
            else:
                print(f"   ⬇️ {col}: {old_pct:.1f}% → {new_pct:.1f}% ({new_pct-old_pct:.1f}%)")
    
    except Exception as e:
        print(f"\nНе удалось сравнить с исходным методом: {e}")
    
    return df

if __name__ == "__main__":
    result_df = main()