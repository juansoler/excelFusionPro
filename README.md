# Excel Fusion Pro Portable v2

> Asistente inteligente de normalización, validación y fusión de datos Excel.
> Aplicación portable para Windows — no requiere instalación.

[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![PySide6](https://img.shields.io/badge/GUI-PySide6-41cd52.svg)](https://doc.qt.io/qtforpython-6/)
[![pandas](https://img.shields.io/badge/data-pandas-150458.svg)](https://pandas.pydata.org/)

## Características

### 🧠 Matching inteligente de columnas
- Normalización automática de nombres (tildes, abreviaturas, símbolos)
- 4 métricas de similitud con **rapidfuzz** (ratio, partial, token sort, token set)
- Clasificación por confianza: fuerte (≥90%), probable (75-89%), débil (60-74%)
- Diccionario de equivalencias editable (NIF↔CIF↔Documento, Teléfono↔Móvil↔Phone...)

### 📊 Análisis y preprocesado
- Detección automática de la fila de cabecera (6 factores de puntuación)
- Detección de columnas vacías, duplicadas, con errores Excel
- Detección de 12 tipos de datos (email, NIF/CIF/NIE, IBAN, teléfono, fecha...)
- Validación de documentos españoles (NIF, CIF, NIE con letra de control)
- Informe de compatibilidad por semáforo (verde/amarillo/rojo)

### 🔀 5 modos de fusión
| Modo | Descripción |
|------|-------------|
| **Completa** | Todas las columnas de todos los archivos |
| **Conservadora** | Solo columnas presentes en todos los archivos |
| **Vertical** | Apilar filas secuencialmente |
| **Por clave** | Fusionar usando una columna común (NIF, ID...) |
| **Con plantilla** | Adaptar todo a una estructura destino predefinida |

### ✅ Validaciones y transformaciones
- 14 validadores: email, teléfono, NIF/CIF/NIE, IBAN, fecha, número, importe, porcentaje...
- 25+ transformaciones: trim, mayúsculas/minúsculas, normalizar teléfono/NIF/IBAN...
- Detección de duplicados, importes negativos, fechas futuras/imposibles
- Columnas de auditoría (archivo origen, hoja, fila, hash, timestamp, usuario)

### 🎨 Interfaz gráfica profesional
- Wizard de 9 pasos con navegación lateral
- Drag & drop de archivos
- Vista previa de datos en cada paso
- Tarjetas de decisión con soluciones propuestas y explicaciones
- Tema visual profesional con PySide6 + QSS
- "Recetas rápidas": fusionar solo comunes, aceptar >90%, preguntar cada uno...

### 💾 Perfiles y plantillas reutilizables
- Guardar/cargar perfiles de mapeo de columnas (JSON)
- Plantillas de destino (definir estructura final deseada)
- Importar plantillas desde un Excel de referencia
- Aplicación automática con revisión previa

### 📄 Informes profesionales
- HTML con CSS profesional (imprimible)
- PDF vía ReportLab
- JSON con todos los detalles
- Log de texto para auditoría

### 🖥️ CLI para automatización
```bash
ExcelFusionPro.exe merge --input "C:\excels" --profile "perfil.json" --output "fusion.xlsx" --report "informe.html"
```

### 📦 Portable
- Un solo directorio, sin instalación
- Configuración guardada localmente (nada en Registro ni Program Files)
- Ejecutable generado con PyInstaller

---

## Captura del flujo

```
Archivos → Hojas → Cabeceras → Preprocesado → Compatibilidad → Mapeo → Validación → Exportar → Resumen
```

## Ejemplo real

**Entrada:**
- `clientes_enero.xlsx`: Nombre | DNI | Teléfono | Fecha Alta
- `clientes_febrero.xlsx`: Cliente | NIF/CIF | Móvil | Alta | Observaciones
- `clientes_marzo.xlsx`: Razón Social | Documento | Phone | Fecha registro

**Salida (mapeo automático):**
- Nombre + Cliente + Razón Social → **Nombre** (76-100% confianza)
- DNI + NIF/CIF + Documento → **Documento** (100% confianza)
- Teléfono + Móvil + Phone → **Telefono** (100% confianza)
- Fecha Alta + Alta + Fecha registro → **Fecha Alta** (76-100% confianza)
- Observaciones → se mantiene como columna extra

---

## Requisitos

- **Python 3.12+**
- Windows 10/11 (64-bit)

## Instalación

### Desde código fuente

```bash
git clone https://github.com/tu-usuario/excel-fusion-pro.git
cd excel-fusion-pro
pip install -r requirements.txt
python app/main.py
```

### Ejecutable portable

1. Descarga `ExcelFusionPro.zip` de la sección [Releases](https://github.com/tu-usuario/excel-fusion-pro/releases)
2. Extrae en cualquier carpeta
3. Ejecuta `ExcelFusionPro.exe`

O construye tu propio ejecutable:

```bash
python build.py
```

El ejecutable se generará en `dist/ExcelFusionPro/`.

## Uso

### Interfaz gráfica

```bash
python app/main.py
```

Sigue el wizard de 9 pasos:
1. Arrastra o selecciona archivos Excel (.xls, .xlsx, .xlsm)
2. Elige las hojas de datos
3. Revisa/ajusta la fila de cabecera detectada
4. Revisa el preprocesado y problemas detectados
5. Consulta el informe de compatibilidad
6. Ajusta el mapeo de columnas (la pantalla principal)
7. Revisa errores de validación
8. Configura formato de salida y exporta
9. Revisa el resumen final

### Línea de comandos

```bash
# Fusión básica de todos los Excel de una carpeta
python app/main.py --input "C:\Mis Excel" --output "fusion.xlsx"

# Con perfil guardado e informe
python app/main.py --input "C:\datos" --profile "clientes_mensual.json" --output "resultado.xlsx" --report "informe.html"

# Modo conservador (solo columnas comunes)
python app/main.py --input "C:\datos" --mode conservative --output "comunes.xlsx"
```

### Generar datos de prueba

```bash
python tests/generate_test_data.py
```

Genera 7 archivos Excel con distintas estructuras, extensiones y problemas en `tests/test_data/`.

## Estructura del proyecto

```
excel-fusion-pro/
├── app/
│   ├── main.py                    # Entry point (GUI + CLI)
│   ├── config/                    # Configuración y constantes
│   ├── core/                      # Motor de fusión
│   │   ├── file_scanner.py        # Escáner de archivos
│   │   ├── excel_reader.py        # Lector multi-engine
│   │   ├── header_detector.py     # Detector de cabeceras
│   │   ├── schema_analyzer.py     # Analizador de esquemas
│   │   ├── column_normalizer.py   # Normalizador de nombres
│   │   ├── column_matcher.py      # Matching inteligente
│   │   ├── type_detector.py       # Detector de tipos
│   │   ├── validation_engine.py   # Motor de validación
│   │   ├── decision_engine.py     # Motor de decisiones
│   │   ├── merge_engine.py        # Motor de fusión (5 modos)
│   │   ├── profile_manager.py     # Gestor de perfiles
│   │   ├── template_manager.py    # Gestor de plantillas
│   │   ├── report_generator.py    # Generador de informes
│   │   └── audit_logger.py        # Logger de auditoría
│   ├── ui/                        # Interfaz gráfica (PySide6)
│   │   ├── main_window.py         # Ventana principal
│   │   ├── pages/                 # 9 páginas del wizard
│   │   ├── widgets/               # Componentes reutilizables
│   │   └── styles/                # Hojas de estilo QSS
│   ├── models/                    # Modelos de datos (Pydantic v2)
│   └── utils/                     # Utilidades
├── tests/                         # Tests unitarios
├── build.py                       # Script de empaquetado
├── requirements.txt               # Dependencias
└── LICENSE                        # Licencia MIT
```

## Stack tecnológico

| Componente | Tecnología |
|------------|-----------|
| Lenguaje | Python 3.12 |
| Interfaz gráfica | PySide6 (Qt 6) |
| Motor de datos | pandas |
| Excel .xlsx/.xlsm | openpyxl |
| Excel .xls | xlrd |
| Exportación | xlsxwriter / openpyxl |
| Matching columnas | rapidfuzz (4 métricas) |
| Validaciones | Pydantic v2 |
| Fechas | python-dateutil |
| Informes HTML/PDF | Jinja2 + ReportLab |
| Empaquetado | PyInstaller (onedir) |

## Tests

```bash
pytest tests/ -v
```

48 tests cubriendo:
- Normalización de columnas
- Matching con rapidfuzz
- Detección de tipos (NIF, email, IBAN...)
- Validaciones
- Motor de fusión (todos los modos)
- Motor de decisiones
- Detector de cabeceras
- Modelos Pydantic (serialización JSON)
- Utilidades

## Licencia

MIT © 2025 — Ver archivo [LICENSE](LICENSE) para más detalles.

---

**Hecho con ❤️ para los que trabajan con Excels que no se entienden entre sí.**
