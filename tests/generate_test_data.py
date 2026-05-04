"""
Generate test Excel files for Excel Fusion Pro testing.
Creates files with different structures, issues, and edge cases.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
import random

random.seed(42)
np.random.seed(42)


def generate_test_files(output_dir: str = None):
    """Generate test Excel files."""
    if output_dir is None:
        output_dir = Path(__file__).parent / "test_data"
    else:
        output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"Generating test files in: {output_dir}")

    # Common data
    nombres = ["Juan Perez", "Maria Garcia", "Carlos Lopez", "Ana Martinez",
               "Pedro Sanchez", "Laura Fernandez", "Diego Torres", "Carmen Ruiz",
               "Javier Alonso", "Isabel Moreno", "Miguel Castro", "Elena Ortiz",
               "Luis Ramirez", "Sara Blanco", "Alberto Cruz"]

    apellidos = ["Garcia", "Martinez", "Lopez", "Sanchez", "Rodriguez",
                 "Fernandez", "Perez", "Gonzalez", "Moreno", "Jimenez"]

    ciudades = ["Madrid", "Barcelona", "Valencia", "Sevilla", "Bilbao",
                "Malaga", "Zaragoza", "Murcia", "Palma", "Las Palmas"]

    emails = lambda nombre: nombre.lower().replace(" ", ".") + "@ejemplo.com"

    # ============================================================
    # File 1: clients_january.xlsx - Standard structure
    # ============================================================
    print("  Generating clients_january.xlsx (standard structure)...")

    n_rows = 50
    df1 = pd.DataFrame({
        "Nombre": [random.choice(nombres) for _ in range(n_rows)],
        "Apellidos": [random.choice(apellidos) for _ in range(n_rows)],
        "DNI": [f"{random.randint(10000000, 99999999)}{'TRWAGMYFPDXBNJZSQVHLCKE'[random.randint(10000000, 99999999) % 23]}" for _ in range(n_rows)],
        "Telefono": [f"+34 {random.randint(600000000, 699999999)}" for _ in range(n_rows)],
        "Email": [emails(random.choice(nombres)) for _ in range(n_rows)],
        "Ciudad": [random.choice(ciudades) for _ in range(n_rows)],
        "Fecha Alta": [(datetime(2020, 1, 1) + timedelta(days=random.randint(0, 1500))).strftime("%d/%m/%Y") for _ in range(n_rows)],
        "Activo": [random.choice(["Si", "No"]) for _ in range(n_rows)],
        "Observaciones": [random.choice(["", "VIP", "Preferente", "", "Nuevo"]) for _ in range(n_rows)],
    })

    # Add some intentional issues
    df1.loc[5, "Email"] = "correo_invalido"
    df1.loc[10, "DNI"] = "00000000X"
    df1.loc[15, "Telefono"] = ""
    df1.loc[20, "Fecha Alta"] = "99/99/9999"

    with pd.ExcelWriter(output_dir / "clientes_enero.xlsx", engine='openpyxl') as writer:
        df1.to_excel(writer, sheet_name="Datos", index=False)
        pd.DataFrame({"Nota": ["Hoja auxiliar"]}).to_excel(writer, sheet_name="Notas", index=False)

    # ============================================================
    # File 2: clients_february.xlsx - Different column names
    # ============================================================
    print("  Generating clients_february.xlsx (different column names)...")

    n_rows = 45
    df2 = pd.DataFrame({
        "Cliente": [random.choice(nombres) for _ in range(n_rows)],
        "NIF/CIF": [f"{random.randint(10000000, 99999999)}{'TRWAGMYFPDXBNJZSQVHLCKE'[random.randint(10000000, 99999999) % 23]}" for _ in range(n_rows)],
        "Movil": [f"+34 {random.randint(600000000, 699999999)}" for _ in range(n_rows)],
        "Correo": [emails(random.choice(nombres)) for _ in range(n_rows)],
        "Poblacion": [random.choice(ciudades) for _ in range(n_rows)],
        "Alta": [(datetime(2020, 1, 1) + timedelta(days=random.randint(0, 1500))).strftime("%Y-%m-%d") for _ in range(n_rows)],
        "CP": [f"{random.randint(10000, 52000)}" for _ in range(n_rows)],
        "Estado": [random.choice(["Activo", "Inactivo"]) for _ in range(n_rows)],
    })

    df2.loc[7, "Correo"] = "mal@formato"
    df2.loc[12, "CP"] = "1234"

    with pd.ExcelWriter(output_dir / "clientes_febrero.xlsx", engine='openpyxl') as writer:
        df2.to_excel(writer, sheet_name="Clientes", index=False)

    # ============================================================
    # File 3: suppliers.xls (old format) - with header in row 3
    # ============================================================
    print("  Generating suppliers.xls (old format, header row 3)...")

    n_rows = 30
    df3_data = {
        "Razon Social": [f"Empresa {i+1} S.L." for i in range(n_rows)],
        "C.I.F.": [f"{chr(65+random.randint(0,25))}{random.randint(10000000, 99999999)}" for _ in range(n_rows)],
        "Telefono Fijo": [f"91{random.randint(1000000, 9999999)}" for _ in range(n_rows)],
        "E-mail": [emails(f"contacto{random.randint(1,100)}") for _ in range(n_rows)],
        "Localidad": [random.choice(ciudades) for _ in range(n_rows)],
        "F. Registro": [(datetime(2019, 1, 1) + timedelta(days=random.randint(0, 2000))).strftime("%d-%m-%Y") for _ in range(n_rows)],
        "Importe": [round(random.uniform(100, 10000), 2) for _ in range(n_rows)],
        "Notas": [random.choice(["", "Pendiente revision", "", "Urgente"]) for _ in range(n_rows)],
    }

    df3 = pd.DataFrame(df3_data)

    with pd.ExcelWriter(output_dir / "proveedores.xls", engine='openpyxl') as writer:
        empty = pd.DataFrame([[""] * len(df3.columns)] * 3, columns=df3.columns)
        empty.to_excel(writer, sheet_name="Proveedores", index=False, startrow=0)
        df3.to_excel(writer, sheet_name="Proveedores", index=False, startrow=4, header=False)

    # ============================================================
    # File 4: clients_march.xlsx - Extra columns
    # ============================================================
    print("  Generating clients_march.xlsx (extra columns)...")

    n_rows = 55
    df4 = pd.DataFrame({
        "Nombre Completo": [random.choice(nombres) for _ in range(n_rows)],
        "Documento": [f"{random.randint(10000000, 99999999)}{'TRWAGMYFPDXBNJZSQVHLCKE'[random.randint(10000000, 99999999) % 23]}" for _ in range(n_rows)],
        "Phone": [f"+34 {random.randint(600000000, 699999999)}" for _ in range(n_rows)],
        "Email": [emails(random.choice(nombres)) for _ in range(n_rows)],
        "Ciudad": [random.choice(ciudades) for _ in range(n_rows)],
        "Fecha Registro": [(datetime(2020, 1, 1) + timedelta(days=random.randint(0, 1500))).strftime("%d/%m/%Y") for _ in range(n_rows)],
        "Sector": [random.choice(["Tecnologia", "Salud", "Finanzas", "Retail", "Construccion"]) for _ in range(n_rows)],
        "Web": [f"www.empresa{random.randint(1,100)}.com" for _ in range(n_rows)],
        "IBAN": [f"ES{random.randint(10000000000000000000, 99999999999999999999)}" for _ in range(n_rows)],
        "Comments": [random.choice(["", "OK", "", "Revisar"]) for _ in range(n_rows)],
    })

    df4.loc[3, "Web"] = "url-invalida"
    df4.loc[8, "Phone"] = "no-telefono"

    with pd.ExcelWriter(output_dir / "clientes_marzo.xlsx", engine='openpyxl') as writer:
        df4.to_excel(writer, sheet_name="Hoja1", index=False)

    # ============================================================
    # File 5: datos_varios.xlsx - Issue-heavy
    # ============================================================
    print("  Generating datos_varios.xlsx (issue-heavy)...")

    n_rows = 40
    df5 = pd.DataFrame({
        "Nombre": [random.choice(nombres) for _ in range(n_rows)],
        "Nombre ": [random.choice(nombres) for _ in range(n_rows)],
        "telefono": [f"+34 {random.randint(600000000, 699999999)}" for _ in range(n_rows)],
        "": [""] * n_rows,
        "Ciudad": [random.choice(ciudades) for _ in range(n_rows)],
        "Fecha": [(datetime(2020, 1, 1) + timedelta(days=random.randint(0, 1500))).strftime("%d/%m/%Y") for _ in range(n_rows)],
        "Importe EUR": [round(random.uniform(-100, 5000), 2) for _ in range(n_rows)],
        "Importe USD": [round(random.uniform(10, 10000), 2) for _ in range(n_rows)],
    })

    df5.loc[2, "Importe EUR"] = "N/A"
    df5.loc[5, "Fecha"] = "fecha_desconocida"

    with pd.ExcelWriter(output_dir / "datos_varios.xlsx", engine='openpyxl') as writer:
        df5.to_excel(writer, sheet_name="Principal", index=False)
        pd.DataFrame().to_excel(writer, sheet_name="Vacia", index=False)

    # ============================================================
    # File 6: large_file.xlsx - Bigger file with many rows
    # ============================================================
    print("  Generating large_file.xlsx (200+ rows)...")

    n_rows = 250
    df6 = pd.DataFrame({
        "ID": range(1, n_rows + 1),
        "Nombre": [random.choice(nombres) for _ in range(n_rows)],
        "Documento": [f"{random.randint(10000000, 99999999)}{'TRWAGMYFPDXBNJZSQVHLCKE'[random.randint(10000000, 99999999) % 23]}" for _ in range(n_rows)],
        "Email": [emails(random.choice(nombres)) for _ in range(n_rows)],
        "Telefono": [f"+34 {random.randint(600000000, 699999999)}" for _ in range(n_rows)],
        "Ciudad": [random.choice(ciudades) for _ in range(n_rows)],
        "Importe": [round(random.uniform(50, 5000), 2) for _ in range(n_rows)],
        "Fecha": [(datetime(2020, 1, 1) + timedelta(days=random.randint(0, 1500))).strftime("%d/%m/%Y") for _ in range(n_rows)],
        "Categoria": [random.choice(["A", "B", "C", "D"]) for _ in range(n_rows)],
        "Notas": [random.choice(["", "OK", "Pendiente", "", "", "Urgente"]) for _ in range(n_rows)],
    })

    with pd.ExcelWriter(output_dir / "gran_archivo.xlsx", engine='openpyxl') as writer:
        df6.to_excel(writer, sheet_name="Datos", index=False)

    # ============================================================
    # File 7: macro_file.xlsm - Macro-enabled file
    # ============================================================
    print("  Generating macro_file.xlsm (macro-enabled)...")

    n_rows = 20
    df7 = pd.DataFrame({
        "Nombre": [random.choice(nombres) for _ in range(n_rows)],
        "DNI": [f"{random.randint(10000000, 99999999)}{'TRWAGMYFPDXBNJZSQVHLCKE'[random.randint(10000000, 99999999) % 23]}" for _ in range(n_rows)],
        "Importe": [round(random.uniform(100, 5000), 2) for _ in range(n_rows)],
        "Fecha": [(datetime(2020, 1, 1) + timedelta(days=random.randint(0, 1500))).strftime("%d/%m/%Y") for _ in range(n_rows)],
        "Estado": [random.choice(["OK", "Pendiente", "Error"]) for _ in range(n_rows)],
    })

    with pd.ExcelWriter(output_dir / "macro_file.xlsm", engine='openpyxl') as writer:
        df7.to_excel(writer, sheet_name="Datos", index=False)

    # Summary
    all_files = list(output_dir.glob("*.xls*"))
    print(f"\nGenerated {len(all_files)} test files:")
    for f in sorted(all_files):
        size_kb = f.stat().st_size / 1024
        print(f"  {f.name} ({size_kb:.1f} KB)")

    return list(output_dir.glob("*.xls*"))


if __name__ == "__main__":
    generate_test_files()
