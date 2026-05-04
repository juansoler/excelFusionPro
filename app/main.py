"""
Excel Fusion Pro Portable v2
Main entry point - supports GUI and CLI modes.
"""
import sys
import os
import argparse

# Ensure app directory is in path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run_gui():
    """Launch the graphical user interface."""
    from PySide6.QtWidgets import QApplication
    from app.ui.main_window import MainWindow
    from app.utils.paths import ensure_dirs
    from app.core.log_setup import setup_app_logging

    # Setup
    ensure_dirs()
    setup_app_logging()

    # Create Qt application
    app = QApplication(sys.argv)
    app.setApplicationName("Excel Fusion Pro Portable")
    app.setApplicationVersion("2.0.0")
    app.setOrganizationName("ExcelFusionPro")

    # Apply Windows-specific styling
    if sys.platform == "win32":
        app.setStyle("Fusion")

    # Create and show main window
    window = MainWindow()
    window.show()

    # Run event loop
    sys.exit(app.exec())


def run_cli(args):
    """Run in command-line mode."""
    import json
    from app.core.file_scanner import FileScanner
    from app.core.excel_reader import ExcelReader
    from app.core.header_detector import HeaderDetector
    from app.core.schema_analyzer import SchemaAnalyzer
    from app.core.column_normalizer import ColumnNormalizer
    from app.core.column_matcher import ColumnMatcher
    from app.core.merge_engine import MergeEngine
    from app.core.profile_manager import ProfileManager
    from app.core.report_generator import ReportGenerator
    from app.core.audit_logger import AuditLogger
    from app.core.log_setup import setup_app_logging
    from app.utils.paths import ensure_dirs

    ensure_dirs()
    setup_app_logging()

    logger = AuditLogger()

    print("=" * 60)
    print("  Excel Fusion Pro Portable v2 - CLI Mode")
    print("=" * 60)

    try:
        # Step 1: Scan input files
        input_path = args.input
        if not os.path.exists(input_path):
            print(f"ERROR: Input path not found: {input_path}")
            return 1

        scanner = FileScanner()

        if os.path.isdir(input_path):
            files = scanner.scan_directory(input_path)
        else:
            files = scanner.scan_batch([input_path])

        valid_files = [f for f in files if f.status.value in ('read_ok', 'warning')]

        if not valid_files:
            print("ERROR: No valid Excel files found.")
            return 1

        print(f"\nFound {len(valid_files)} valid file(s):")
        for f in valid_files:
            print(f"  - {f.filename} ({f.extension})")

        # Step 2: Read sheets
        reader = ExcelReader()
        header_detector = HeaderDetector()
        normalizer = ColumnNormalizer()
        matcher = ColumnMatcher(normalizer)
        analyzer = SchemaAnalyzer()

        # Load profile if specified
        profile = None
        if args.profile:
            pm = ProfileManager()
            try:
                profile = pm.load_profile(args.profile)
                print(f"\nProfile loaded: {profile.name}")
            except Exception as e:
                print(f"WARNING: Could not load profile: {e}")

        # Read all data
        all_columns = {}
        dataframes = []

        for file_info in valid_files:
            sheets = reader.get_sheets(file_info.path)
            if not sheets:
                continue

            # Use first sheet with data
            sheet = next((s for s in sheets if s.has_data), sheets[0])

            # Detect header
            raw_data = reader.read_raw_data(file_info.path, sheet.name)
            header_row, confidence, _ = header_detector.detect_header_row(raw_data)

            print(f"\n{file_info.filename}: Using sheet '{sheet.name}', header row {header_row + 1} (confidence: {confidence:.0f}%)")

            # Read data
            df = reader.read_sheet(file_info.path, sheet.name, header_row=header_row)

            # Analyze
            analysis = analyzer.analyze_sheet(df, file_info.filename, sheet.name)
            all_columns[file_info.filename] = analysis.get('columns', [])
            dataframes.append(df)

        # Step 3: Match columns
        print("\n" + "=" * 40)
        print("Column matching:")

        mappings = matcher.match_all_to_all(all_columns)

        # Apply profile if available
        if profile:
            mappings = ProfileManager().apply_profile(profile, mappings)

        for m in mappings:
            status = "\u2713" if m.accepted else " "
            print(f"  [{status}] {m.source_file}: {m.source_column} -> {m.target_column} ({m.confidence:.0f}%)")

        # Step 4: Merge
        engine = MergeEngine()

        if args.mode == "vertical":
            result_df = engine.merge_vertical(dataframes, mappings, add_audit_columns=True)
        elif args.mode == "conservative":
            result_df = engine.merge_conservative(dataframes, mappings, add_audit_columns=True)
        else:
            result_df = engine.merge_complete(dataframes, mappings, add_audit_columns=True)

        print(f"\nMerge result: {len(result_df)} rows, {len(result_df.columns)} columns")

        # Step 5: Export
        output = args.output or "fusion.xlsx"

        if output.endswith('.csv'):
            engine.export_to_csv(result_df, output)
        else:
            if not output.endswith('.xlsx'):
                output += '.xlsx'
            engine.export_to_excel(result_df, output)

        print(f"\nExported to: {os.path.abspath(output)}")

        # Step 6: Report
        if args.report:
            result = engine.get_merge_stats(result_df, dataframes)
            rg = ReportGenerator()
            report_html = rg.generate_user_report(result, valid_files, mappings)

            report_path = args.report
            if not report_path.endswith('.html'):
                report_path += '.html'
            rg.save_report(report_html, report_path)
            print(f"Report saved to: {os.path.abspath(report_path)}")

        print("\nDone.")
        return 0

    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1

    finally:
        logger.close()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Excel Fusion Pro Portable v2 - Intelligent Excel merge tool"
    )
    parser.add_argument(
        "--input", "-i",
        help="Input file or directory containing Excel files"
    )
    parser.add_argument(
        "--output", "-o",
        help="Output file path (default: fusion.xlsx)"
    )
    parser.add_argument(
        "--profile", "-p",
        help="Path to merge profile JSON file"
    )
    parser.add_argument(
        "--mode", "-m",
        choices=["vertical", "conservative", "complete"],
        default="complete",
        help="Merge mode (default: complete)"
    )
    parser.add_argument(
        "--report", "-r",
        help="Generate HTML report at specified path"
    )
    parser.add_argument(
        "--cli", action="store_true",
        help="Force CLI mode even if no input is specified"
    )

    args = parser.parse_args()

    # If input is provided, run in CLI mode
    if args.input:
        sys.exit(run_cli(args))
    elif args.cli:
        print("ERROR: --cli requires --input to be specified.")
        parser.print_help()
        sys.exit(1)
    else:
        # Run GUI
        run_gui()


if __name__ == "__main__":
    main()
