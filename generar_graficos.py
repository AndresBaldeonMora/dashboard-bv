import plotly.express as px
import pandas as pd

# Cargar los datos
df = pd.read_csv('notas_universitarias.csv')

# 1. Crear una columna unificada 'nota' para usarla en los gráficos
nota_cols = [col for col in df.columns if col.startswith('LAB') or col.startswith('TRA') or col.startswith('PAR') or col.startswith('FIN') or col.startswith('EVP')]  # Lista de columnas de notas
df_melted = df.melt(id_vars=['carrera', 'semestre'], value_vars=nota_cols, value_name='nota', var_name='evaluacion')

# 2. Gráfico de Distribución de Notas por Evaluación
fig1 = px.histogram(df_melted, x="nota", color="evaluacion", title="Distribución de Notas por Evaluación", barmode="stack")
fig1.update_layout(bargap=0.2)

# 3. Promedio de Notas por Carrera
# Primero calculamos el promedio de las notas por carrera
df_avg_carrera = df_melted.groupby('carrera')['nota'].mean().reset_index()

fig2 = px.bar(df_avg_carrera, x='carrera', y='nota', title="Promedio de Notas por Carrera")
fig2.update_layout(barmode='group')

# 4. Promedio de Notas por Semestre
df_avg_semestre = df_melted.groupby('semestre')['nota'].mean().reset_index()

fig3 = px.line(df_avg_semestre, x='semestre', y='nota', title="Promedio de Notas por Semestre")

# 5. Desviación Estándar de las Notas por Carrera
df_std_carrera = df_melted.groupby('carrera')['nota'].std().reset_index()

fig4 = px.bar(df_std_carrera, x='carrera', y='nota', title="Desviación Estándar de las Notas por Carrera")

# 6. Promedio de Notas por Asignatura
df_avg_asignatura = df_melted.groupby('evaluacion')['nota'].mean().reset_index()

fig5 = px.bar(df_avg_asignatura, x='evaluacion', y='nota', title="Promedio de Notas por Asignatura")

# Mostrar los gráficos
fig1.show()
fig2.show()
fig3.show()
fig4.show()
fig5.show()
