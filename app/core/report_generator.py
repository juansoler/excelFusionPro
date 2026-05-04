import json
import os
from datetime import datetime
from typing import Optional

from app.models.export_model import MergeResult


class ReportGenerator:
    """Generates merge reports in HTML, PDF, JSON, and TXT formats."""

    def __init__(self, template_dir: Optional[str] = None):
        self.template_dir = template_dir

    def generate_technical_report(self, merge_result: MergeResult,
                                  files_info: list,
                                  decisions: list,
                                  issues: list,
                                  transformations: list) -> str:
        lines = []
        lines.append(self._section("1. Resumen", self._summary_cards_html(merge_result)))
        lines.append(self._section("2. Archivos procesados", self._files_table_html(files_info)))
        lines.append(self._section("3. Archivos excluidos", self._excluded_files_html(files_info)))
        lines.append(self._section("4. Hojas utilizadas", self._sheets_html(files_info)))
        lines.append(self._section("5. Cabeceras detectadas", self._headers_html(files_info)))
        lines.append(self._section("6. Columnas encontradas y mapeadas", self._decisions_table_html(decisions)))
        lines.append(self._section("7. Transformaciones aplicadas", self._transformations_html(transformations)))
        lines.append(self._section("8. Resultados de validacion", self._issues_html(issues)))
        lines.append(self._section("9. Estadisticas finales", self._final_stats_html(merge_result)))

        body = "\n".join(lines)
        title = "Excel Fusion Pro – Informe Tecnico"
        return self._build_html_document(title, body)

    def generate_user_report(self, merge_result: MergeResult,
                             files_info: list,
                             decisions: list) -> str:
        lines = []
        lines.append(self._summary_cards_html(merge_result))
        lines.append(self._section("Resumen de archivos", self._files_table_html(files_info)))
        lines.append(self._section("Mapeo de columnas", self._decisions_table_html(decisions)))
        lines.append(self._section("Recomendaciones", self._recommendations_html(merge_result, decisions)))

        body = "\n".join(lines)
        title = "Excel Fusion Pro – Informe de Fusion"
        return self._build_html_document(title, body)

    def generate_pdf_report(self, html_content: str, output_path: str) -> str:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib import colors
            from reportlab.lib.units import mm
        except ImportError:
            raise ImportError(
                "reportlab is required for PDF generation. Install it with: pip install reportlab"
            )

        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=15 * mm,
            leftMargin=15 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
            title="Excel Fusion Pro – Informe",
            author="Excel Fusion Pro",
        )

        styles = getSampleStyleSheet()
        style_normal = styles["Normal"]
        style_heading = styles["Heading1"]

        story = []
        story.append(Paragraph("Excel Fusion Pro – Informe de Fusion", style_heading))
        story.append(Spacer(1, 6 * mm))
        story.append(Paragraph(
            f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}",
            ParagraphStyle("Timestamp", parent=style_normal, fontSize=8, textColor=colors.grey)
        ))
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(
            f"Archivos procesados: {self._html_escape(str(merge_result.files_processed))} | "
            f"Filas totales: {self._html_escape(str(merge_result.total_rows))} | "
            f"Columnas: {self._html_escape(str(merge_result.total_columns))} | "
            f"Errores: {self._html_escape(str(len(merge_result.errors)))}",
            style_normal
        ))
        story.append(Spacer(1, 10 * mm))

        doc.build(story)
        return output_path

    def generate_pdf_simple(self, merge_result: MergeResult,
                            files_info: list,
                            output_path: str) -> str:
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib import colors
            from reportlab.lib.units import mm
        except ImportError:
            raise ImportError(
                "reportlab is required for PDF generation. Install it with: pip install reportlab"
            )

        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=15 * mm,
            leftMargin=15 * mm,
            topMargin=15 * mm,
            bottomMargin=15 * mm,
            title="Excel Fusion Pro – Informe",
            author="Excel Fusion Pro",
        )

        styles = getSampleStyleSheet()
        story = []

        story.append(Paragraph("Excel Fusion Pro – Informe de Fusion", styles["Heading1"]))
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph(
            f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}<br/>"
            f"Estado: {'EXITO' if merge_result.success else 'ERROR'}<br/>"
            f"Archivos procesados: {merge_result.files_processed}<br/>"
            f"Archivos excluidos: {merge_result.files_excluded}<br/>"
            f"Filas totales: {merge_result.total_rows}<br/>"
            f"Columnas totales: {merge_result.total_columns}<br/>"
            f"Incidencias encontradas: {merge_result.issues_found}<br/>"
            f"Transformaciones aplicadas: {merge_result.transformations_applied}<br/>"
            f"Tiempo: {merge_result.elapsed_seconds:.2f} segundos<br/>"
            f"Archivo de salida: {merge_result.output_file or 'N/A'}",
            styles["Normal"],
        ))

        if files_info:
            story.append(Spacer(1, 6 * mm))
            story.append(Paragraph("Archivos procesados", styles["Heading2"]))
            table_data = [["Archivo", "Hojas", "Estado"]]
            for fi in files_info:
                filename = getattr(fi, "filename", "") or ""
                status = getattr(fi, "status", "pending")
                sheets = getattr(fi, "sheets", [])
                sheet_count = str(len(sheets)) if sheets else "0"
                table_data.append([filename, sheet_count, str(status)])
            t = Table(table_data, colWidths=[80 * mm, 30 * mm, 60 * mm])
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4472C4")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            story.append(t)

        doc.build(story)
        return output_path

    def generate_json_report(self, merge_result: MergeResult,
                             files_info: list,
                             decisions: list,
                             issues: list) -> str:
        report = {
            "generated_at": datetime.now().isoformat(),
            "summary": merge_result.model_dump(mode="json"),
            "files": [],
            "decisions": [],
            "issues": [],
        }

        for fi in files_info:
            if hasattr(fi, "model_dump"):
                report["files"].append(fi.model_dump(mode="json"))
            elif isinstance(fi, dict):
                report["files"].append(fi)
            else:
                report["files"].append(str(fi))

        for d in decisions:
            if hasattr(d, "model_dump"):
                report["decisions"].append(d.model_dump(mode="json"))
            elif isinstance(d, dict):
                report["decisions"].append(d)

        for issue in issues:
            if hasattr(issue, "model_dump"):
                report["issues"].append(issue.model_dump(mode="json"))
            elif isinstance(issue, dict):
                report["issues"].append(issue)

        return json.dumps(report, indent=2, ensure_ascii=False, default=str)

    def generate_text_log(self, merge_result: MergeResult,
                          files_info: list,
                          decisions: list) -> str:
        lines = []
        lines.append("=" * 60)
        lines.append("  Excel Fusion Pro – Registro de Fusion")
        lines.append("=" * 60)
        lines.append(f"Fecha: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"Estado: {'EXITO' if merge_result.success else 'FALLO'}")
        lines.append(f"Archivo de salida: {merge_result.output_file or 'N/A'}")
        lines.append("")
        lines.append("-" * 40)
        lines.append("RESUMEN")
        lines.append("-" * 40)
        lines.append(f"  Archivos procesados:    {merge_result.files_processed}")
        lines.append(f"  Archivos excluidos:     {merge_result.files_excluded}")
        lines.append(f"  Hojas utilizadas:       {merge_result.sheets_used}")
        lines.append(f"  Filas totales:          {merge_result.total_rows}")
        lines.append(f"  Columnas totales:       {merge_result.total_columns}")
        lines.append(f"  Incidencias:            {merge_result.issues_found}")
        lines.append(f"  Transformaciones:       {merge_result.transformations_applied}")
        lines.append(f"  Columnas mantenidas:    {merge_result.columns_kept}")
        lines.append(f"  Columnas descartadas:   {merge_result.columns_dropped}")
        lines.append(f"  Columnas renombradas:   {merge_result.columns_renamed}")
        lines.append(f"  Columnas fusionadas:    {merge_result.columns_merged}")
        lines.append(f"  Columnas creadas:       {merge_result.columns_created}")
        lines.append(f"  Tiempo:                 {merge_result.elapsed_seconds:.2f}s")
        lines.append("")

        if files_info:
            lines.append("-" * 40)
            lines.append("ARCHIVOS")
            lines.append("-" * 40)
            for fi in files_info:
                name = getattr(fi, "filename", "") or getattr(fi, "path", "") or ""
                status = getattr(fi, "status", "pending")
                sheets = getattr(fi, "sheets", [])
                lines.append(f"  [{status}] {name} ({len(sheets)} hojas)")

        if decisions:
            lines.append("")
            lines.append("-" * 40)
            lines.append("DECISIONES")
            lines.append("-" * 40)
            for d in decisions:
                accepted = "ACEPTADA" if getattr(d, "accepted", False) else "PENDIENTE"
                action = getattr(d, "chosen_action", "") or "sin accion"
                explanation = getattr(d, "explanation", "") or ""
                lines.append(f"  [{accepted}] {action}: {explanation[:100]}")

        if merge_result.errors:
            lines.append("")
            lines.append("-" * 40)
            lines.append("ERRORES")
            lines.append("-" * 40)
            for err in merge_result.errors:
                lines.append(f"  - {err}")

        lines.append("")
        lines.append("=" * 60)
        return "\n".join(lines)

    def save_report(self, content: str, output_path: str,
                    format: str = "html") -> str:
        os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
        encoding = "utf-8" if format in ("html", "json", "txt") else "utf-8"
        with open(output_path, "w", encoding=encoding) as f:
            f.write(content)
        return output_path

    def generate_summary_text(self, merge_result: MergeResult) -> str:
        parts = []
        if merge_result.files_processed > 0:
            parts.append(f"{merge_result.files_processed} archivos fusionados correctamente")
        if merge_result.files_excluded > 0:
            parts.append(f"{merge_result.files_excluded} archivo(s) excluido(s)")
        if merge_result.total_columns > 0:
            parts.append(f"{merge_result.total_columns} columnas finales")
        if merge_result.total_rows > 0:
            parts.append(f"{merge_result.total_rows:,} filas generadas".replace(",", "."))
        if merge_result.issues_found > 0:
            parts.append(f"{merge_result.issues_found} incidencias detectadas")
        if merge_result.transformations_applied > 0:
            parts.append(f"{merge_result.transformations_applied} transformaciones aplicadas")
        if merge_result.elapsed_seconds > 0:
            parts.append(f"completado en {merge_result.elapsed_seconds:.1f}s")

        if not parts:
            return "No se generaron resultados."

        return ". ".join(parts) + "."

    def _build_html_document(self, title: str, body: str,
                             include_css: bool = True) -> str:
        css = self._get_default_css() if include_css else ""
        return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{self._html_escape(title)}</title>
<style>
{css}
</style>
</head>
<body>
<div class="container">
<header>
<h1>{self._html_escape(title)}</h1>
<p class="timestamp">Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}</p>
</header>
{body}
<footer>
<p>Excel Fusion Pro &mdash; Informe generado automaticamente</p>
</footer>
</div>
</body>
</html>"""

    def _get_default_css(self) -> str:
        return """
:root {
    --primary: #4472C4;
    --success: #2E7D32;
    --warning: #E65100;
    --danger: #C62828;
    --bg: #F5F7FA;
    --card-bg: #FFFFFF;
    --border: #E0E0E0;
    --text: #212121;
    --text-secondary: #616161;
    --radius: 8px;
}

* { box-sizing: border-box; margin: 0; padding: 0; }

body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.6;
}

.container {
    max-width: 1100px;
    margin: 0 auto;
    padding: 20px;
}

header {
    background: var(--primary);
    color: white;
    padding: 24px 32px;
    border-radius: var(--radius);
    margin-bottom: 24px;
}

header h1 {
    font-size: 1.6em;
    font-weight: 600;
}

.timestamp {
    font-size: 0.85em;
    opacity: 0.85;
    margin-top: 4px;
}

.summary-cards {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 16px;
    margin-bottom: 24px;
}

.card {
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px;
    text-align: center;
    box-shadow: 0 1px 3px rgba(0,0,0,0.06);
}

.card-number {
    font-size: 2em;
    font-weight: 700;
    color: var(--primary);
}

.card-success .card-number { color: var(--success); }
.card-warning .card-number { color: var(--warning); }
.card-danger .card-number { color: var(--danger); }

.card-label {
    font-size: 0.85em;
    color: var(--text-secondary);
    margin-top: 4px;
}

section {
    background: var(--card-bg);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 24px;
    margin-bottom: 20px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.04);
}

section h2 {
    font-size: 1.15em;
    font-weight: 600;
    color: var(--primary);
    margin-bottom: 16px;
    padding-bottom: 8px;
    border-bottom: 2px solid var(--primary);
}

table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.9em;
}

th {
    background: var(--primary);
    color: white;
    padding: 10px 12px;
    text-align: left;
    font-weight: 600;
    white-space: nowrap;
}

td {
    padding: 8px 12px;
    border-bottom: 1px solid var(--border);
    vertical-align: top;
}

tr:nth-child(even) td {
    background: #F8F9FB;
}

.badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 0.8em;
    font-weight: 600;
    white-space: nowrap;
}

.badge-success { background: #E8F5E9; color: var(--success); }
.badge-warning { background: #FFF3E0; color: var(--warning); }
.badge-danger { background: #FFEBEE; color: var(--danger); }
.badge-info { background: #E3F2FD; color: #1565C0; }

.recommendations {
    list-style: none;
    padding: 0;
}

.recommendations li {
    padding: 8px 12px;
    margin-bottom: 6px;
    background: #F5F7FA;
    border-left: 4px solid var(--primary);
    border-radius: 0 var(--radius) var(--radius) 0;
}

footer {
    text-align: center;
    color: var(--text-secondary);
    font-size: 0.8em;
    margin-top: 24px;
    padding: 16px 0;
}

@media print {
    body { background: white; }
    .container { max-width: none; padding: 0; }
    section { box-shadow: none; break-inside: avoid; }
    header { border-radius: 0; }
}
"""

    def _section(self, title: str, content: str) -> str:
        return f'<section>\n<h2>{self._html_escape(title)}</h2>\n{content}\n</section>'

    def _summary_cards_html(self, merge_result: MergeResult) -> str:
        success = merge_result.success
        cards = [
            ("Archivos procesados", merge_result.files_processed, ""),
            ("Archivos excluidos", merge_result.files_excluded, "card-warning" if merge_result.files_excluded > 0 else ""),
            ("Columnas totales", merge_result.total_columns, ""),
            ("Filas totales", f"{merge_result.total_rows:,}".replace(",", "."), ""),
            ("Incidencias", merge_result.issues_found, "card-warning" if merge_result.issues_found > 0 else ""),
            ("Transformaciones", merge_result.transformations_applied, ""),
            ("Tiempo", f"{merge_result.elapsed_seconds:.1f}s", ""),
            ("Estado", "Exito" if success else "Error", "card-success" if success else "card-danger"),
        ]

        card_html = '<div class="summary-cards">\n'
        for label, value, extra_class in cards:
            card_html += f'  <div class="card {extra_class}">\n'
            card_html += f'    <div class="card-number">{self._html_escape(str(value))}</div>\n'
            card_html += f'    <div class="card-label">{self._html_escape(label)}</div>\n'
            card_html += f'  </div>\n'
        card_html += '</div>'
        return card_html

    def _files_table_html(self, files_info: list) -> str:
        if not files_info:
            return '<p class="no-data">No hay archivos procesados.</p>'

        rows = ""
        for fi in files_info:
            name = getattr(fi, "filename", "") or getattr(fi, "path", "") or ""
            status = str(getattr(fi, "status", "pending"))
            sheets = getattr(fi, "sheets", [])
            sheet_names = ", ".join(
                getattr(s, "name", str(s)) for s in sheets
            ) if sheets else "N/A"
            rows_count = sum(
                getattr(s, "rows_count", 0) for s in sheets
            ) if sheets else 0
            cols_count = sum(
                getattr(s, "columns_count", 0) for s in sheets
            ) if sheets else 0

            badge_class = "badge-success" if status in ("read_ok", "ReadOk") else (
                "badge-warning" if status == "warning" else "badge-danger"
            )

            rows += (
                f'<tr>'
                f'<td>{self._html_escape(str(name))}</td>'
                f'<td>{self._html_escape(str(sheet_names)[:100])}</td>'
                f'<td>{rows_count}</td>'
                f'<td>{cols_count}</td>'
                f'<td><span class="badge {badge_class}">{self._html_escape(status)}</span></td>'
                f'</tr>\n'
            )

        return (
            '<table>\n'
            '<thead><tr>'
            '<th>Archivo</th><th>Hojas</th><th>Filas</th><th>Columnas</th><th>Estado</th>'
            '</tr></thead>\n'
            f'<tbody>\n{rows}</tbody>\n'
            '</table>'
        )

    def _excluded_files_html(self, files_info: list) -> str:
        excluded = [
            fi for fi in files_info
            if str(getattr(fi, "status", "")) in ("excluded", "invalid", "Excluded", "Invalid")
        ]
        if not excluded:
            return '<p class="no-data">No se excluyeron archivos.</p>'

        rows = ""
        for fi in excluded:
            name = getattr(fi, "filename", "") or getattr(fi, "path", "") or ""
            reason = getattr(fi, "error_message", "") or str(getattr(fi, "status", ""))
            rows += (
                f'<tr>'
                f'<td>{self._html_escape(str(name))}</td>'
                f'<td>{self._html_escape(str(reason))}</td>'
                f'</tr>\n'
            )

        return (
            '<table>\n'
            '<thead><tr><th>Archivo</th><th>Motivo</th></tr></thead>\n'
            f'<tbody>\n{rows}</tbody>\n'
            '</table>'
        )

    def _sheets_html(self, files_info: list) -> str:
        if not files_info:
            return '<p class="no-data">Sin datos de hojas.</p>'

        rows = ""
        for fi in files_info:
            fname = getattr(fi, "filename", "") or getattr(fi, "path", "") or ""
            sheets = getattr(fi, "sheets", [])
            for s in sheets:
                sname = getattr(s, "name", str(s))
                selected = getattr(s, "selected", False)
                rows_count = getattr(s, "rows_count", 0)
                rows += (
                    f'<tr>'
                    f'<td>{self._html_escape(str(fname))}</td>'
                    f'<td>{self._html_escape(str(sname))}</td>'
                    f'<td>{rows_count}</td>'
                    f'<td><span class="badge {"badge-success" if selected else "badge-warning"}">'
                    f'{"Si" if selected else "No"}</span></td>'
                    f'</tr>\n'
                )

        return (
            '<table>\n'
            '<thead><tr><th>Archivo</th><th>Hoja</th><th>Filas</th><th>Usada</th></tr></thead>\n'
            f'<tbody>\n{rows}</tbody>\n'
            '</table>'
        )

    def _headers_html(self, files_info: list) -> str:
        if not files_info:
            return '<p class="no-data">Sin cabeceras detectadas.</p>'

        rows = ""
        for fi in files_info:
            fname = getattr(fi, "filename", "") or getattr(fi, "path", "") or ""
            sheets = getattr(fi, "sheets", [])
            for s in sheets:
                sname = getattr(s, "name", str(s))
                header_row = getattr(s, "header_row", None) or getattr(s, "detected_header_row", None)
                confidence = getattr(s, "header_confidence", None)
                confidence_str = f"{confidence:.0f}%" if isinstance(confidence, (int, float)) else "N/A"
                row_display = str(header_row + 1) if header_row is not None else "No detectada"
                rows += (
                    f'<tr>'
                    f'<td>{self._html_escape(str(fname))}</td>'
                    f'<td>{self._html_escape(str(sname))}</td>'
                    f'<td>{row_display}</td>'
                    f'<td>{confidence_str}</td>'
                    f'</tr>\n'
                )

        return (
            '<table>\n'
            '<thead><tr><th>Archivo</th><th>Hoja</th><th>Fila cabecera</th><th>Confianza</th></tr></thead>\n'
            f'<tbody>\n{rows}</tbody>\n'
            '</table>'
        )

    def _decisions_table_html(self, decisions: list) -> str:
        if not decisions:
            return '<p class="no-data">Sin decisiones de mapeo.</p>'

        rows = ""
        for d in decisions:
            accepted = getattr(d, "accepted", False)
            action = getattr(d, "chosen_action", "") or getattr(d, "suggested_action", "") or "sin accion"
            source_col = getattr(d, "source_column", "") or ""
            target_col = getattr(d, "target_column", "") or ""
            explanation = getattr(d, "explanation", "") or ""
            confidence = getattr(d, "confidence", 0)

            badge_class = "badge-success" if accepted else "badge-warning"
            status_text = "Aceptada" if accepted else "Pendiente"

            rows += (
                f'<tr>'
                f'<td>{self._html_escape(str(source_col))}</td>'
                f'<td>{self._html_escape(str(target_col))}</td>'
                f'<td>{self._html_escape(str(action))}</td>'
                f'<td>{confidence:.0f}%</td>'
                f'<td><span class="badge {badge_class}">{status_text}</span></td>'
                f'<td>{self._html_escape(str(explanation)[:120])}</td>'
                f'</tr>\n'
            )

        return (
            '<table>\n'
            '<thead><tr>'
            '<th>Origen</th><th>Destino</th><th>Accion</th><th>Confianza</th><th>Estado</th><th>Explicacion</th>'
            '</tr></thead>\n'
            f'<tbody>\n{rows}</tbody>\n'
            '</table>'
        )

    def _transformations_html(self, transformations: list) -> str:
        if not transformations:
            return '<p class="no-data">No se aplicaron transformaciones.</p>'

        rows = ""
        for t in transformations:
            if isinstance(t, dict):
                col = t.get("column", t.get("source_column", ""))
                action = t.get("action", t.get("transformation", ""))
                affected = t.get("rows_affected", t.get("count", ""))
            else:
                col = getattr(t, "source_column", "") or ""
                action = getattr(t, "action", "") or getattr(t, "transformation", "") or ""
                affected = getattr(t, "rows_affected", "") or ""

            rows += (
                f'<tr>'
                f'<td>{self._html_escape(str(col))}</td>'
                f'<td>{self._html_escape(str(action))}</td>'
                f'<td>{self._html_escape(str(affected))}</td>'
                f'</tr>\n'
            )

        return (
            '<table>\n'
            '<thead><tr><th>Columna</th><th>Transformacion</th><th>Filas afectadas</th></tr></thead>\n'
            f'<tbody>\n{rows}</tbody>\n'
            '</table>'
        )

    def _issues_html(self, issues: list) -> str:
        if not issues:
            return '<p class="no-data">Sin incidencias detectadas.</p>'

        rows = ""
        for issue in issues:
            if isinstance(issue, dict):
                itype = issue.get("issue_type", "")
                severity = issue.get("severity", "warning")
                file_name = issue.get("file", "")
                message = issue.get("message", "")
                resolved = issue.get("resolved", False)
            else:
                itype = getattr(issue, "issue_type", "") or ""
                severity = getattr(issue, "severity", "warning")
                file_name = getattr(issue, "file", "") or ""
                message = getattr(issue, "message", "") or ""
                resolved = getattr(issue, "resolved", False)

            sev_class = "badge-danger" if severity in ("error", "critical") else (
                "badge-warning" if severity == "warning" else "badge-info"
            )
            res_badge = "badge-success" if resolved else "badge-warning"
            res_text = "Resuelta" if resolved else "Pendiente"

            rows += (
                f'<tr>'
                f'<td><span class="badge {sev_class}">{self._html_escape(str(severity))}</span></td>'
                f'<td>{self._html_escape(str(itype))}</td>'
                f'<td>{self._html_escape(str(file_name))}</td>'
                f'<td>{self._html_escape(str(message)[:120])}</td>'
                f'<td><span class="badge {res_badge}">{res_text}</span></td>'
                f'</tr>\n'
            )

        return (
            '<table>\n'
            '<thead><tr><th>Severidad</th><th>Tipo</th><th>Archivo</th><th>Mensaje</th><th>Estado</th></tr></thead>\n'
            f'<tbody>\n{rows}</tbody>\n'
            '</table>'
        )

    def _final_stats_html(self, merge_result: MergeResult) -> str:
        stats = [
            ("Archivos procesados", merge_result.files_processed),
            ("Archivos excluidos", merge_result.files_excluded),
            ("Hojas utilizadas", merge_result.sheets_used),
            ("Total filas", f"{merge_result.total_rows:,}".replace(",", ".")),
            ("Total columnas", merge_result.total_columns),
            ("Incidencias encontradas", merge_result.issues_found),
            ("Incidencias resueltas", merge_result.issues_resolved),
            ("Transformaciones aplicadas", merge_result.transformations_applied),
            ("Columnas mantenidas", merge_result.columns_kept),
            ("Columnas descartadas", merge_result.columns_dropped),
            ("Columnas renombradas", merge_result.columns_renamed),
            ("Columnas fusionadas", merge_result.columns_merged),
            ("Columnas creadas", merge_result.columns_created),
            ("Tiempo total", f"{merge_result.elapsed_seconds:.2f} segundos"),
            ("Archivo de salida", merge_result.output_file or "N/A"),
        ]

        rows = ""
        for label, value in stats:
            rows += (
                f'<tr>'
                f'<td><strong>{self._html_escape(label)}</strong></td>'
                f'<td>{self._html_escape(str(value))}</td>'
                f'</tr>\n'
            )

        return (
            '<table>\n'
            f'<tbody>\n{rows}</tbody>\n'
            '</table>'
        )

    def _recommendations_html(self, merge_result: MergeResult, decisions: list) -> str:
        recs = []

        if not merge_result.success:
            recs.append("La fusion no se completo correctamente. Revise los errores reportados.")
        if merge_result.files_excluded > 0:
            recs.append(f"Se excluyeron {merge_result.files_excluded} archivo(s). Verifique que no contengan datos necesarios.")
        if merge_result.issues_found > 0:
            recs.append(f"Se detectaron {merge_result.issues_found} incidencias. Revise las no resueltas antes de usar los datos.")
        if merge_result.columns_dropped > 0:
            recs.append(f"Se descartaron {merge_result.columns_dropped} columnas. Confirme que no eran necesarias.")

        pending = sum(1 for d in decisions if not getattr(d, "accepted", False))
        if pending > 0:
            recs.append(f"Quedan {pending} decisiones pendientes de aceptar. Revise el mapeo de columnas.")

        if not recs:
            recs.append("No hay recomendaciones adicionales. La fusion se completo sin incidencias destacables.")

        items = "\n".join(f"<li>{self._html_escape(r)}</li>" for r in recs)
        return f'<ul class="recommendations">\n{items}\n</ul>'

    @staticmethod
    def _html_escape(text: str) -> str:
        return (
            str(text)
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;")
        )
