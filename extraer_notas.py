#!/usr/bin/env python3
"""
Script para extraer notas de PDFs universitarios y generar análisis
Universidad Ricardo Palma - Biología y Medicina Veterinaria
Autor: Asistente IA
Fecha: 2025
"""

import pandas as pd
import pdfplumber
import re
import os
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import numpy as np
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Configuración de visualización
plt.style.use('default')
sns.set_palette("husl")

class NotasExtractor:
    def __init__(self):
        self.data = []
        self.df_consolidated = None
        
        # Mapeo de archivos PDF con sus configuraciones
        self.pdf_configs = {
            "2025-1-BIOLOGÍA.pdf": {
                "semestre": "2025-1",
                "carrera": "Biología",
                "expected_columns": ["Nro", "Código", "Nombre", "LAB1", "TRA1", "PAR1", "FIN1", "SUS1", "PPar0", "PFinal"]
            },
            "2024-2-BIOLOGIA.pdf": {
                "semestre": "2024-2", 
                "carrera": "Biología",
                "expected_columns": ["Nro", "Código", "Nombre", "LAB1", "TMO1", "EXP1", "EVA1", "PAR1", "FIN1", "SUS1", "PPar0", "PFinal"]
            },
            "2024-2-medicina vterinaria.pdf": {
                "semestre": "2024-2",
                "carrera": "Medicina Veterinaria", 
                "expected_columns": ["Nro", "Código", "Nombre", "EVP1", "EVP2", "EVP3", "EVP4", "TRA1", "NPA1", "PRT1", "PRT2", "PRT3", "PRT4", "PAR1", "FIN1", "SUS1", "PPar0", "PFinal"]
            },
            "2025-1-MEDICINA VETERINARIA.pdf": {
                "semestre": "2025-1",
                "carrera": "Medicina Veterinaria",
                "expected_columns": ["Nro", "Código", "Nombre", "PRA1", "PRA2", "TRA1", "NPA1", "PAR1", "FIN1", "SUS1", "PPar0", "PFinal"]
            }
        }

    def extract_metadata_from_text(self, text):
        """Extrae metadatos del texto del PDF"""
        metadata = {}
        
        # Extraer profesor
        profesor_match = re.search(r'PROFESOR[A-Z\s]*:\s*([^\n\r]+)', text)
        if profesor_match:
            metadata['profesor'] = profesor_match.group(1).strip()
            
        # Extraer asignatura
        asignatura_match = re.search(r'ASIGNATURA[A-Z\s]*:\s*\[([^\]]+)\]\s*-\s*([^\n\r]+)', text)
        if asignatura_match:
            metadata['codigo_asignatura'] = asignatura_match.group(1).strip()
            metadata['asignatura'] = asignatura_match.group(2).strip()
            
        # Extraer currículo y grupo
        curriculo_match = re.search(r'CURRÍCULO:\s*(\d+)', text)
        if curriculo_match:
            metadata['curriculo'] = curriculo_match.group(1)
            
        grupo_match = re.search(r'GRUPO:\s*(\d+)', text)
        if grupo_match:
            metadata['grupo'] = grupo_match.group(1)
            
        # Extraer créditos
        creditos_match = re.search(r'CRÉDITOS:\s*([\d.]+)', text)
        if creditos_match:
            metadata['creditos'] = float(creditos_match.group(1))
            
        return metadata

    def detect_table_structure(self, page):
        """Detecta la estructura de la tabla automáticamente"""
        # Intentar múltiples métodos de extracción
        
        # Método 1: Extract tables
        tables = page.extract_tables()
        if tables:
            for table in tables:
                if len(table) >= 2:  # Al menos header + 1 fila
                    headers = table[0] if table[0] else []
                    if len(headers) >= 5:  # Debe tener al menos 5 columnas
                        # Limpiar headers
                        clean_headers = []
                        for h in headers:
                            if h and str(h).strip():
                                clean_headers.append(str(h).strip())
                            else:
                                clean_headers.append(f"Col_{len(clean_headers)}")
                        
                        # Filtrar filas de datos
                        data_rows = []
                        for row in table[1:]:
                            if row and len(row) >= 3:
                                # Verificar si parece una fila de estudiante
                                first_col = str(row[0]).strip() if row[0] else ""
                                if first_col and (first_col.isdigit() or len(first_col) <= 3):
                                    data_rows.append(row)
                        
                        if data_rows:
                            return clean_headers, data_rows
        
        # Método 2: Buscar texto con patrones de tabla
        text = page.extract_text()
        if not text:
            return None, None
            
        lines = text.split('\n')
        
        # Buscar líneas que contengan "Nro Código Nombre" o similar
        header_line = None
        header_idx = -1
        
        for i, line in enumerate(lines):
            line_upper = line.upper().strip()
            if ('NRO' in line_upper and 'CÓDIGO' in line_upper and 'NOMBRE' in line_upper) or \
               ('NRO' in line_upper and 'CODIGO' in line_upper and 'NOMBRE' in line_upper):
                header_line = line.strip()
                header_idx = i
                break
        
        if not header_line or header_idx == -1:
            return None, None
        
        # Extraer headers dividiendo por espacios múltiples
        headers = [h.strip() for h in header_line.split() if h.strip()]
        
        # Buscar filas de datos después del header
        data_rows = []
        for i in range(header_idx + 1, len(lines)):
            line = lines[i].strip()
            if not line:
                continue
                
            # Intentar detectar si es una fila de datos
            parts = line.split()
            if len(parts) >= 3:
                first_part = parts[0]
                if first_part.isdigit() and len(first_part) <= 3:
                    # Parece ser una fila de estudiante
                    # Intentar parsear la línea completa
                    row_data = self._parse_student_row(line, len(headers))
                    if row_data and len(row_data) >= 3:
                        data_rows.append(row_data)
        
        if headers and data_rows:
            return headers, data_rows
            
        return None, None
    
    def _parse_student_row(self, line, expected_cols):
        """Parsea una línea de estudiante intentando extraer todos los campos"""
        parts = line.split()
        
        if len(parts) < 3:
            return None
        
        # Intentar reconstruir los campos
        result = []
        
        # Nro (primer campo, debe ser número)
        if parts[0].isdigit():
            result.append(parts[0])
        else:
            return None
        
        # Código (segundo campo, debe ser numérico largo)
        if len(parts) > 1 and len(parts[1]) >= 6 and parts[1].isdigit():
            result.append(parts[1])
        else:
            return None
        
        # Nombre - puede estar en múltiples partes
        # Buscar donde terminan las palabras del nombre y empiezan los números
        name_parts = []
        numeric_parts = []
        
        name_ended = False
        for part in parts[2:]:
            if not name_ended and (part.replace('.', '').replace(',', '').isdigit() or part == '00'):
                name_ended = True
                numeric_parts.append(part)
            elif name_ended:
                numeric_parts.append(part)
            else:
                name_parts.append(part)
        
        if name_parts:
            result.append(' '.join(name_parts))
        else:
            return None
        
        # Agregar las notas numéricas
        result.extend(numeric_parts)
        
        # Rellenar con ceros si no hay suficientes columnas
        while len(result) < expected_cols:
            result.append('0')
        
        return result[:expected_cols]  # Truncar si hay demasiadas

    def clean_numeric_value(self, value):
        """Limpia y convierte valores numéricos"""
        if value is None or value == '' or str(value).strip() == '':
            return 0.0
            
        # Convertir a string y limpiar
        value_str = str(value).strip()
        
        # Si es "00" o similar, convertir a 0
        if value_str in ['00', '0', '']:
            return 0.0
            
        try:
            # Intentar convertir directamente
            return float(value_str)
        except:
            # Si falla, extraer números del string
            numbers = re.findall(r'\d+\.?\d*', value_str)
            if numbers:
                return float(numbers[0])
            return 0.0

    def process_pdf(self, pdf_path):
        """Procesa un PDF individual"""
        if not os.path.exists(pdf_path):
            print(f"❌ Archivo no encontrado: {pdf_path}")
            return []
            
        filename = os.path.basename(pdf_path)
        config = self.pdf_configs.get(filename, {})
        
        print(f"📄 Procesando: {filename}")
        print(f"   Carrera: {config.get('carrera', 'Desconocida')}")
        print(f"   Semestre: {config.get('semestre', 'Desconocido')}")
        
        extracted_data = []
        metadata = {}
        
        try:
            with pdfplumber.open(pdf_path) as pdf:
                total_pages = len(pdf.pages)
                print(f"   Páginas: {total_pages}")
                
                for page_num, page in enumerate(pdf.pages, 1):
                    if page_num % 20 == 0:
                        print(f"   Procesando página {page_num}/{total_pages}")
                        
                    # Extraer texto para metadatos (solo primera página)
                    if page_num == 1:
                        text = page.extract_text()
                        metadata = self.extract_metadata_from_text(text)
                        print(f"   Profesor: {metadata.get('profesor', 'No encontrado')}")
                        print(f"   Asignatura: {metadata.get('asignatura', 'No encontrada')}")
                    
                    # Debug: Ver el contenido de la primera página
                    if page_num == 1:
                        text_sample = page.extract_text()
                        if text_sample:
                            lines = text_sample.split('\n')[:20]  # Primeras 20 líneas
                            print(f"   📝 Muestra de texto página 1:")
                            for i, line in enumerate(lines):
                                if line.strip():
                                    print(f"      L{i+1}: {line[:80]}{'...' if len(line) > 80 else ''}")
                        
                        # También mostrar las tablas detectadas
                        tables = page.extract_tables()
                        print(f"   📊 Tablas detectadas: {len(tables) if tables else 0}")
                        if tables:
                            for i, table in enumerate(tables[:2]):  # Solo las primeras 2
                                print(f"      Tabla {i+1}: {len(table)} filas, {len(table[0]) if table else 0} columnas")
                                if table and table[0]:
                                    headers_preview = [str(h)[:15] for h in table[0][:5]]
                                    print(f"      Headers: {headers_preview}")
                    
                    # Detectar estructura de tabla
                    headers, rows = self.detect_table_structure(page)
                    
                    if not headers or not rows:
                        if page_num == 1:
                            print(f"   ❌ No se detectó tabla válida en página {page_num}")
                        continue
                    
                    if page_num <= 3 or len(extracted_data) == 0:  # Debug para primeras páginas
                        print(f"   ✅ Página {page_num}: {len(rows)} filas encontradas")
                        print(f"      Headers detectados: {headers}")
                        if rows:
                            print(f"      Primera fila: {[str(r)[:20] if r else 'None' for r in rows[0][:5]]}")
                        
                    # Procesar cada fila
                    for row_idx, row in enumerate(rows):
                        if not row or len(row) < 3:  # Necesitamos al menos Nro, Código, Nombre
                            continue
                        
                        # Verificar que realmente sea una fila de estudiante válida
                        nro = str(row[0]).strip() if row[0] else ""
                        codigo = str(row[1]).strip() if len(row) > 1 and row[1] else ""
                        nombre = str(row[2]).strip() if len(row) > 2 and row[2] else ""
                        
                        # Validaciones básicas
                        if not (nro.isdigit() and len(codigo) >= 6 and nombre):
                            if page_num <= 2 and row_idx < 3:  # Debug primeras filas
                                print(f"      ❌ Fila {row_idx+1} rechazada: nro='{nro}', codigo='{codigo}', nombre='{nombre}'")
                            continue
                        
                        if len(extracted_data) < 5:  # Debug primeros estudiantes
                            print(f"      ✅ Estudiante: {nro} - {codigo} - {nombre}")
                            
                        # Crear registro
                        record = {
                            'semestre': config.get('semestre', 'Desconocido'),
                            'carrera': config.get('carrera', 'Desconocida'),
                            'profesor': metadata.get('profesor', 'No especificado'),
                            'asignatura': metadata.get('asignatura', 'No especificada'),
                            'codigo_asignatura': metadata.get('codigo_asignatura', 'No especificado'),
                            'grupo': metadata.get('grupo', ''),
                            'curriculo': metadata.get('curriculo', ''),
                            'creditos': metadata.get('creditos', 0),
                            'pagina': page_num,
                            'archivo_origen': filename,
                            'nro': nro,
                            'codigo': codigo,
                            'nombre': nombre
                        }
                        
                        # Procesar notas (columnas después de Nombre)
                        for i, (header, value) in enumerate(zip(headers[3:], row[3:]), 3):
                            if header and header not in ['Nro', 'Código', 'Nombre']:
                                record[header] = self.clean_numeric_value(value)
                        
                        extracted_data.append(record)
                
                print(f"   ✅ Extraídos {len(extracted_data)} registros válidos")
                
        except Exception as e:
            print(f"   ❌ Error procesando {filename}: {str(e)}")
            import traceback
            traceback.print_exc()
            
        return extracted_data

    def consolidate_data(self, pdf_paths):
        """Consolida datos de todos los PDFs"""
        print("\n🔄 Iniciando extracción de datos...")
        
        all_data = []
        for pdf_path in pdf_paths:
            data = self.process_pdf(pdf_path)
            all_data.extend(data)
            
        if not all_data:
            print("❌ No se encontraron datos en ningún PDF")
            return None
            
        # Crear DataFrame
        self.df_consolidated = pd.DataFrame(all_data)
        
        print(f"\n✅ Consolidación completada:")
        print(f"   Total registros: {len(self.df_consolidated)}")
        print(f"   Carreras: {self.df_consolidated['carrera'].nunique()}")
        print(f"   Semestres: {self.df_consolidated['semestre'].nunique()}")
        
        # Debug: Mostrar las columnas disponibles
        print(f"\n🔍 Debug - Columnas disponibles:")
        print(f"   {list(self.df_consolidated.columns)}")
        
        return self.df_consolidated

    def save_to_csv(self, output_path='notas_universitarias.csv'):
        """Guarda los datos consolidados en CSV"""
        if self.df_consolidated is None:
            print("❌ No hay datos para guardar")
            return False
            
        try:
            self.df_consolidated.to_csv(output_path, index=False, encoding='utf-8')
            print(f"📊 CSV guardado: {output_path}")
            return True
        except Exception as e:
            print(f"❌ Error guardando CSV: {str(e)}")
            return False

    def generate_summary_stats(self):
        """Genera estadísticas resumidas"""
        if self.df_consolidated is None:
            return None
            
        # Identificar columnas de notas (numéricas, excluyendo metadatos)
        numeric_cols = self.df_consolidated.select_dtypes(include=[np.number]).columns
        note_cols = [col for col in numeric_cols if col not in ['creditos', 'pagina']]
        
        summary = {
            'general': {
                'total_estudiantes': len(self.df_consolidated),
                'carreras': list(self.df_consolidated['carrera'].unique()),
                'semestres': list(self.df_consolidated['semestre'].unique()),
                'asignaturas': len(self.df_consolidated['asignatura'].unique())
            },
            'por_carrera': self.df_consolidated.groupby('carrera').size().to_dict(),
            'por_semestre': self.df_consolidated.groupby('semestre').size().to_dict(),
            'notas_promedio': {}
        }
        
        # Calcular promedios por carrera y semestre
        for carrera in self.df_consolidated['carrera'].unique():
            df_carrera = self.df_consolidated[self.df_consolidated['carrera'] == carrera]
            summary['notas_promedio'][carrera] = {}
            
            for semestre in df_carrera['semestre'].unique():
                df_subset = df_carrera[df_carrera['semestre'] == semestre]
                
                # Calcular promedio de todas las notas (excluyendo 0s)
                all_notes = []
                for col in note_cols:
                    if col in df_subset.columns:
                        notes = df_subset[col].values
                        all_notes.extend([n for n in notes if n > 0])  # Excluir 0s
                
                if all_notes:
                    summary['notas_promedio'][carrera][semestre] = {
                        'promedio': round(np.mean(all_notes), 2),
                        'mediana': round(np.median(all_notes), 2),
                        'std': round(np.std(all_notes), 2),
                        'min': round(min(all_notes), 2),
                        'max': round(max(all_notes), 2)
                    }
        
        return summary

    def create_visualizations(self):
        """Crea visualizaciones con matplotlib y plotly"""
        if self.df_consolidated is None:
            print("❌ No hay datos para visualizar")
            return
            
        print("📈 Generando visualizaciones...")
        
        # Debug: Verificar columnas disponibles
        print(f"🔍 Columnas en DataFrame: {list(self.df_consolidated.columns)}")
        
        # Crear directorio para gráficos
        os.makedirs('visualizaciones', exist_ok=True)
        
        # 1. Distribución por carrera y semestre
        plt.figure(figsize=(12, 8))
        
        plt.subplot(2, 2, 1)
        carrera_counts = self.df_consolidated['carrera'].value_counts()
        plt.pie(carrera_counts.values, labels=carrera_counts.index, autopct='%1.1f%%')
        plt.title('Distribución por Carrera')
        
        plt.subplot(2, 2, 2)
        semestre_counts = self.df_consolidated['semestre'].value_counts()
        plt.bar(semestre_counts.index, semestre_counts.values)
        plt.title('Estudiantes por Semestre')
        plt.xticks(rotation=45)
        
        # 2. Análisis de notas
        numeric_cols = self.df_consolidated.select_dtypes(include=[np.number]).columns
        note_cols = [col for col in numeric_cols if col not in ['creditos', 'pagina']]
        
        print(f"🔍 Columnas de notas identificadas: {note_cols}")
        
        if note_cols:
            # Preparar datos para análisis de notas
            all_notes_data = []
            for _, row in self.df_consolidated.iterrows():
                for col in note_cols:
                    if col in row and row[col] > 0:  # Solo notas válidas
                        all_notes_data.append({
                            'carrera': row['carrera'],
                            'semestre': row['semestre'],
                            'nota': row[col],
                            'tipo_evaluacion': col
                        })
            
            print(f"🔍 Total de notas para análisis: {len(all_notes_data)}")
            
            if all_notes_data:
                df_notas = pd.DataFrame(all_notes_data)
                
                plt.subplot(2, 2, 3)
                sns.boxplot(data=df_notas, x='carrera', y='nota')
                plt.title('Distribución de Notas por Carrera')
                plt.xticks(rotation=45)
                
                plt.subplot(2, 2, 4)
                sns.histplot(data=df_notas, x='nota', hue='semestre', alpha=0.7)
                plt.title('Histograma de Notas por Semestre')
        
        plt.tight_layout()
        plt.savefig('visualizaciones/analisis_general.png', dpi=300, bbox_inches='tight')
        plt.show()
        
        # Visualización interactiva con Plotly
        try:
            self._create_plotly_visualizations()
        except Exception as e:
            print(f"⚠️  Error en visualizaciones Plotly: {str(e)}")
            print("   Continuando con el resto del proceso...")

    def _create_plotly_visualizations(self):
        """Crea visualizaciones interactivas con Plotly"""
        # Preparar datos para Plotly
        numeric_cols = self.df_consolidated.select_dtypes(include=[np.number]).columns
        note_cols = [col for col in numeric_cols if col not in ['creditos', 'pagina']]
        
        if not note_cols:
            return
            
        all_notes_data = []
        for _, row in self.df_consolidated.iterrows():
            for col in note_cols:
                if col in row and row[col] > 0:
                    all_notes_data.append({
                        'estudiante': row.get('nombre', row.get('Nombre', 'Sin nombre')),
                        'carrera': row['carrera'],
                        'semestre': row['semestre'],
                        'asignatura': row['asignatura'],
                        'nota': row[col],
                        'tipo_evaluacion': col
                    })
        
        if not all_notes_data:
            return
            
        df_notas = pd.DataFrame(all_notes_data)
        
        # 1. Gráfico de barras interactivo
        fig1 = px.box(df_notas, x='carrera', y='nota', color='semestre',
                     title='Distribución de Notas por Carrera y Semestre')
        fig1.write_html('visualizaciones/notas_boxplot.html')
        
        # 2. Scatter plot
        avg_by_student = df_notas.groupby(['estudiante', 'carrera', 'semestre'])['nota'].mean().reset_index()
        fig2 = px.scatter(avg_by_student, x='semestre', y='nota', color='carrera',
                         size='nota', hover_data=['estudiante'],
                         title='Promedio de Notas por Estudiante')
        fig2.write_html('visualizaciones/notas_scatter.html')
        
        # 3. Dashboard completo
        self._create_dashboard_html()
        
        print("✅ Visualizaciones guardadas en carpeta 'visualizaciones/'")

    def _create_dashboard_html(self):
        """Crea un dashboard HTML completo"""
        summary = self.generate_summary_stats()
        
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Dashboard - Notas Universitarias</title>
    <meta charset="utf-8">
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        .header {{ text-align: center; color: #2c3e50; }}
        .stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 20px; margin: 20px 0; }}
        .stat-card {{ background: #f8f9fa; padding: 15px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        .chart-container {{ margin: 20px 0; padding: 15px; border: 1px solid #ddd; border-radius: 8px; }}
    </style>
</head>
<body>
    <h1 class="header">📊 Dashboard de Notas Universitarias</h1>
    <p class="header">Universidad Ricardo Palma - Análisis de Rendimiento Académico</p>
    
    <div class="stats-grid">
        <div class="stat-card">
            <h3>📈 Resumen General</h3>
            <p><strong>Total Estudiantes:</strong> {summary['general']['total_estudiantes']}</p>
            <p><strong>Carreras:</strong> {len(summary['general']['carreras'])}</p>
            <p><strong>Semestres:</strong> {len(summary['general']['semestres'])}</p>
            <p><strong>Asignaturas:</strong> {summary['general']['asignaturas']}</p>
        </div>
        
        <div class="stat-card">
            <h3>🎓 Por Carrera</h3>
            {"".join([f"<p><strong>{k}:</strong> {v} estudiantes</p>" for k, v in summary['por_carrera'].items()])}
        </div>
        
        <div class="stat-card">
            <h3>📅 Por Semestre</h3>
            {"".join([f"<p><strong>{k}:</strong> {v} estudiantes</p>" for k, v in summary['por_semestre'].items()])}
        </div>
        
        <div class="stat-card">
            <h3>⏰ Generado</h3>
            <p>{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
        </div>
    </div>
    
    <div class="chart-container">
        <h3>📊 Visualizaciones Disponibles</h3>
        <ul>
            <li><a href="notas_boxplot.html">📦 Distribución de Notas (Box Plot)</a></li>
            <li><a href="notas_scatter.html">🔸 Promedio por Estudiante (Scatter)</a></li>
            <li><a href="../notas_universitarias.csv">📄 Datos CSV</a></li>
        </ul>
    </div>
    
</body>
</html>
"""
        
        with open('visualizaciones/dashboard.html', 'w', encoding='utf-8') as f:
            f.write(html_content)

def main():
    """Función principal"""
    print("🎓 EXTRACTOR DE NOTAS UNIVERSITARIAS")
    print("="*50)
    
    # Inicializar extractor
    extractor = NotasExtractor()
    
    # Lista de archivos PDF (ajustar rutas según sea necesario)
    pdf_files = [
        "2025-1-BIOLOGÍA.pdf",
        "2024-2-BIOLOGIA.pdf", 
        "2024-2-medicina vterinaria.pdf",
        "2025-1-MEDICINA VETERINARIA.pdf"
    ]
    
    # Verificar que los archivos existen
    existing_files = [f for f in pdf_files if os.path.exists(f)]
    if not existing_files:
        print("❌ No se encontraron archivos PDF.")
        print("   Asegúrate de que los PDFs estén en el mismo directorio que este script.")
        print("   Archivos esperados:")
        for f in pdf_files:
            print(f"   - {f}")
        return
    
    print(f"📁 Archivos encontrados: {len(existing_files)}")
    
    # Extraer y consolidar datos
    df = extractor.consolidate_data(existing_files)
    
    if df is not None:
        # Guardar CSV
        extractor.save_to_csv()
        
        # Mostrar estadísticas
        summary = extractor.generate_summary_stats()
        print("\n📊 ESTADÍSTICAS RESUMIDAS:")
        print(f"   Total estudiantes: {summary['general']['total_estudiantes']}")
        print(f"   Carreras: {', '.join(summary['general']['carreras'])}")
        print(f"   Semestres: {', '.join(summary['general']['semestres'])}")
        
        # Crear visualizaciones
        extractor.create_visualizations()
        
        print("\n🎉 ¡Proceso completado exitosamente!")
        print("\n📁 Archivos generados:")
        print("   - notas_universitarias.csv (datos)")
        print("   - visualizaciones/analisis_general.png")
        print("   - visualizaciones/dashboard.html")
        print("   - visualizaciones/notas_boxplot.html")
        print("   - visualizaciones/notas_scatter.html")
        
    else:
        print("❌ No se pudieron procesar los datos")

if __name__ == "__main__":
    main()