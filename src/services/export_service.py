"""
Export Service

Service for exporting index data to Excel format.

Excel Export Features:
----------------------
- Multiple sheets (Performance, Compositions, Changes)
- Clean headers with proper formatting
- Numeric formatting for financial data
- Percentage formatting for returns
- Large number formatting for market caps
- Auto-fit column widths
"""
from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path

import polars as pl
from loguru import logger
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side, numbers
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.utils import get_column_letter

from config.settings import get_settings
from src.core.exceptions import ExportError, DataNotFoundError
from src.models.schemas import ExportDataResponse
from src.repositories.index_repository import IndexRepository
from src.services.interfaces import IExportService


class ExportService(IExportService):
    """
    Service for exporting index data to Excel format.

    Creates well-formatted Excel files with multiple sheets
    containing performance, composition, and change data.

    Attributes:
        index_repo: Repository for index data
        settings: Application settings
        export_dir: Directory for export files
    """

    # Excel styling constants
    HEADER_FONT = Font(bold=True, color="FFFFFF")
    HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    HEADER_ALIGNMENT = Alignment(horizontal="center", vertical="center", wrap_text=True)

    THIN_BORDER = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin")
    )

    def __init__(
            self,
            index_repo: IndexRepository | None = None
    ):
        """
        Initialize the export service.

        Args:
            index_repo: Index repository instance
        """
        self.index_repo = index_repo or IndexRepository()
        self.settings = get_settings()
        self.export_dir = Path(self.settings.export_dir)

        # Ensure export directory exists
        self.export_dir.mkdir(parents=True, exist_ok=True)

    def export_to_excel(
            self,
            start_date: date,
            end_date: date,
            include_performance: bool = True,
            include_compositions: bool = True,
            include_changes: bool = True
    ) -> ExportDataResponse:
        """
        Export index data to Excel file.

        Creates a multi-sheet Excel workbook with requested data.
        """
        logger.info(f"Exporting data from {start_date} to {end_date}")

        # Generate file path
        file_path = self.get_export_file_path(start_date, end_date)

        # Create workbook
        wb = Workbook()

        # Remove default sheet
        default_sheet = wb.active
        wb.remove(default_sheet)

        sheets_included = []

        try:
            # Add Performance sheet
            if include_performance:
                self._add_performance_sheet(wb, start_date, end_date)
                sheets_included.append("Performance")

            # Add Compositions sheet
            if include_compositions:
                self._add_compositions_sheet(wb, start_date, end_date)
                sheets_included.append("Compositions")

            # Add Changes sheet
            if include_changes:
                self._add_changes_sheet(wb, start_date, end_date)
                sheets_included.append("Changes")

            # Add Summary sheet
            self._add_summary_sheet(wb, start_date, end_date, sheets_included)
            sheets_included.insert(0, "Summary")

            # Save workbook
            wb.save(file_path)
            logger.info(f"Export saved to {file_path}")

            # Get file size
            file_size = os.path.getsize(file_path)

            return ExportDataResponse(
                success=True,
                file_path=str(file_path),
                file_name=file_path.name,
                file_size_bytes=file_size,
                sheets_included=sheets_included,
                download_url=f"/downloads/{file_path.name}"
            )

        except Exception as e:
            logger.error(f"Export failed: {e}")
            raise ExportError(
                message=f"Failed to export data: {str(e)}",
                export_type="excel",
                file_path=str(file_path)
            )

    def get_export_file_path(
            self,
            start_date: date,
            end_date: date
    ) -> Path:
        """Generate file path for export."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"index_export_{start_date}_{end_date}_{timestamp}.xlsx"
        return self.export_dir / filename

    def _add_performance_sheet(
            self,
            wb: Workbook,
            start_date: date,
            end_date: date
    ) -> None:
        """Add performance data sheet to workbook."""
        performances = self.index_repo.get_performance_range(start_date, end_date)

        if not performances:
            # Create empty sheet with message
            ws = wb.create_sheet("Performance")
            ws["A1"] = "No performance data available for this date range"
            return

        ws = wb.create_sheet("Performance")

        # Headers
        headers = [
            "Date",
            "Index Value",
            "Daily Return",
            "Daily Return (%)",
            "Cumulative Return",
            "Cumulative Return (%)",
            "Total Market Cap",
            "Constituents"
        ]

        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = self.HEADER_FONT
            cell.fill = self.HEADER_FILL
            cell.alignment = self.HEADER_ALIGNMENT
            cell.border = self.THIN_BORDER

        # Data rows
        for row, perf in enumerate(performances, start=2):
            ws.cell(row=row, column=1, value=perf.date)
            ws.cell(row=row, column=2, value=round(perf.index_value, 4))
            ws.cell(row=row, column=3, value=round(perf.daily_return, 6) if perf.daily_return else None)
            ws.cell(row=row, column=4, value=round(perf.daily_return * 100, 4) if perf.daily_return else None)
            ws.cell(row=row, column=5, value=round(perf.cumulative_return, 6) if perf.cumulative_return else None)
            ws.cell(row=row, column=6, value=round(perf.cumulative_return * 100, 4) if perf.cumulative_return else None)
            ws.cell(row=row, column=7, value=perf.total_market_cap)
            ws.cell(row=row, column=8, value=perf.num_constituents)

            # Apply borders
            for col in range(1, 9):
                ws.cell(row=row, column=col).border = self.THIN_BORDER

        # Format columns
        self._format_column_width(ws)

        # Number formatting
        for row in range(2, len(performances) + 2):
            ws.cell(row=row, column=2).number_format = "#,##0.0000"
            ws.cell(row=row, column=3).number_format = "0.000000"
            ws.cell(row=row, column=4).number_format = "0.0000%"
            ws.cell(row=row, column=5).number_format = "0.000000"
            ws.cell(row=row, column=6).number_format = "0.0000%"
            ws.cell(row=row, column=7).number_format = "#,##0"

    def _add_compositions_sheet(
            self,
            wb: Workbook,
            start_date: date,
            end_date: date
    ) -> None:
        """Add composition data sheet to workbook."""
        compositions = self.index_repo.get_compositions_range(start_date, end_date)

        if not compositions:
            ws = wb.create_sheet("Compositions")
            ws["A1"] = "No composition data available for this date range"
            return

        ws = wb.create_sheet("Compositions")

        # Headers
        headers = [
            "Date",
            "Rank",
            "Symbol",
            "Company Name",
            "Market Cap",
            "Weight",
            "Weight (%)",
            "Close Price"
        ]

        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = self.HEADER_FONT
            cell.fill = self.HEADER_FILL
            cell.alignment = self.HEADER_ALIGNMENT
            cell.border = self.THIN_BORDER

        # Data rows
        row = 2
        for comp_date in sorted(compositions.keys()):
            constituents = compositions[comp_date]

            for constituent in constituents:
                ws.cell(row=row, column=1, value=comp_date)
                ws.cell(row=row, column=2, value=constituent.market_cap_rank)
                ws.cell(row=row, column=3, value=constituent.symbol)
                ws.cell(row=row, column=4, value=constituent.company_name or "")
                ws.cell(row=row, column=5, value=constituent.market_cap)
                ws.cell(row=row, column=6, value=round(constituent.weight, 6))
                ws.cell(row=row, column=7, value=round(constituent.weight * 100, 4))
                ws.cell(row=row, column=8, value=round(constituent.close_price, 2))

                # Apply borders
                for col in range(1, 9):
                    ws.cell(row=row, column=col).border = self.THIN_BORDER

                row += 1

        # Format columns
        self._format_column_width(ws)

        # Number formatting
        for r in range(2, row):
            ws.cell(row=r, column=5).number_format = "#,##0"
            ws.cell(row=r, column=6).number_format = "0.000000"
            ws.cell(row=r, column=7).number_format = "0.0000%"
            ws.cell(row=r, column=8).number_format = "#,##0.00"

    def _add_changes_sheet(
            self,
            wb: Workbook,
            start_date: date,
            end_date: date
    ) -> None:
        """Add composition changes sheet to workbook."""
        changes = self.index_repo.get_composition_changes_range(start_date, end_date)

        if not changes:
            ws = wb.create_sheet("Changes")
            ws["A1"] = "No composition changes in this date range"
            return

        ws = wb.create_sheet("Changes")

        # Headers
        headers = [
            "Date",
            "Symbol",
            "Company Name",
            "Change Type",
            "Previous Rank",
            "New Rank",
            "Market Cap"
        ]

        for col, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col, value=header)
            cell.font = self.HEADER_FONT
            cell.fill = self.HEADER_FILL
            cell.alignment = self.HEADER_ALIGNMENT
            cell.border = self.THIN_BORDER

        # Conditional fill colors for ENTERED/EXITED
        entered_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
        exited_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

        # Data rows
        for row, change in enumerate(changes, start=2):
            ws.cell(row=row, column=1, value=change.date)
            ws.cell(row=row, column=2, value=change.symbol)
            ws.cell(row=row, column=3, value=change.company_name or "")
            ws.cell(row=row, column=4, value=change.change_type)
            ws.cell(row=row, column=5, value=change.previous_rank)
            ws.cell(row=row, column=6, value=change.new_rank)
            ws.cell(row=row, column=7, value=change.market_cap)

            # Apply fill based on change type
            fill = entered_fill if change.change_type == "ENTERED" else exited_fill
            for col in range(1, 8):
                cell = ws.cell(row=row, column=col)
                cell.fill = fill
                cell.border = self.THIN_BORDER

        # Format columns
        self._format_column_width(ws)

        # Number formatting
        for row in range(2, len(changes) + 2):
            ws.cell(row=row, column=7).number_format = "#,##0"

    def _add_summary_sheet(
            self,
            wb: Workbook,
            start_date: date,
            end_date: date,
            sheets_included: list[str]
    ) -> None:
        """Add summary sheet with overview statistics."""
        ws = wb.create_sheet("Summary", 0)  # Insert at beginning

        # Title
        ws["A1"] = "Stock Index Export Summary"
        ws["A1"].font = Font(bold=True, size=16)

        # Export details
        ws["A3"] = "Export Details"
        ws["A3"].font = Font(bold=True)

        details = [
            ("Start Date:", start_date.isoformat()),
            ("End Date:", end_date.isoformat()),
            ("Generated At:", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            ("Sheets Included:", ", ".join(sheets_included))
        ]

        for row, (label, value) in enumerate(details, start=4):
            ws[f"A{row}"] = label
            ws[f"B{row}"] = value
            ws[f"A{row}"].font = Font(bold=True)

        # Performance summary
        performances = self.index_repo.get_performance_range(start_date, end_date)

        if performances:
            ws["A10"] = "Performance Summary"
            ws["A10"].font = Font(bold=True)

            first_perf = performances[0]
            last_perf = performances[-1]
            total_return = (last_perf.index_value / first_perf.index_value) - 1

            perf_stats = [
                ("Trading Days:", len(performances)),
                ("Starting Index Value:", round(first_perf.index_value, 4)),
                ("Ending Index Value:", round(last_perf.index_value, 4)),
                ("Total Return:", f"{total_return * 100:.4f}%"),
            ]

            # Calculate additional stats if we have daily returns
            daily_returns = [p.daily_return for p in performances if p.daily_return]
            if daily_returns:
                import statistics
                avg_return = statistics.mean(daily_returns)
                volatility = statistics.stdev(daily_returns) if len(daily_returns) > 1 else 0

                perf_stats.extend([
                    ("Average Daily Return:", f"{avg_return * 100:.4f}%"),
                    ("Daily Volatility:", f"{volatility * 100:.4f}%"),
                    ("Annualized Volatility:", f"{volatility * (252 ** 0.5) * 100:.2f}%"),
                ])

            for row, (label, value) in enumerate(perf_stats, start=11):
                ws[f"A{row}"] = label
                ws[f"B{row}"] = value
                ws[f"A{row}"].font = Font(bold=True)

        # Composition summary
        compositions = self.index_repo.get_compositions_range(start_date, end_date)
        changes = self.index_repo.get_composition_changes_range(start_date, end_date)

        start_row = 20
        ws[f"A{start_row}"] = "Composition Summary"
        ws[f"A{start_row}"].font = Font(bold=True)

        comp_stats = [
            ("Days with Composition Data:", len(compositions)),
            ("Total Composition Changes:", len(changes)),
            ("Entries:", sum(1 for c in changes if c.change_type == "ENTERED")),
            ("Exits:", sum(1 for c in changes if c.change_type == "EXITED")),
        ]

        for row, (label, value) in enumerate(comp_stats, start=start_row + 1):
            ws[f"A{row}"] = label
            ws[f"B{row}"] = value
            ws[f"A{row}"].font = Font(bold=True)

        # Format column widths
        ws.column_dimensions["A"].width = 25
        ws.column_dimensions["B"].width = 30

    def _format_column_width(self, ws) -> None:
        """Auto-fit column widths based on content."""
        for column_cells in ws.columns:
            length = max(len(str(cell.value or "")) for cell in column_cells)
            adjusted_width = min(length + 2, 50)  # Max width of 50
            column_letter = get_column_letter(column_cells[0].column)
            ws.column_dimensions[column_letter].width = adjusted_width

    def cleanup_old_exports(self, days_to_keep: int = 7) -> int:
        """
        Remove export files older than specified days.

        Args:
            days_to_keep: Number of days to keep files

        Returns:
            Number of files deleted
        """
        import time

        cutoff_time = time.time() - (days_to_keep * 24 * 60 * 60)
        deleted = 0

        for file_path in self.export_dir.glob("*.xlsx"):
            if file_path.stat().st_mtime < cutoff_time:
                try:
                    file_path.unlink()
                    deleted += 1
                    logger.debug(f"Deleted old export: {file_path}")
                except Exception as e:
                    logger.warning(f"Failed to delete {file_path}: {e}")

        if deleted > 0:
            logger.info(f"Cleaned up {deleted} old export files")

        return deleted