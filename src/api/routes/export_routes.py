"""
Export Routes Module

Contains routes for data export functionality.

Endpoints:
- POST /export-data: Export index data to Excel
- GET /downloads/{filename}: Download exported file
"""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from loguru import logger

from config.settings import get_settings
from src.api.dependencies import ExportDep
from src.core.exceptions import ExportError, DataNotFoundError, StockIndexError
from src.models.schemas import ExportDataRequest, ExportDataResponse, ErrorResponse

router = APIRouter(tags=["Export"])


# =============================================================================
# Export Data Endpoint
# =============================================================================

@router.post(
    "/export-data",
    response_model=ExportDataResponse,
    status_code=status.HTTP_200_OK,
    summary="Export Index Data to Excel",
    description="""
    Export index data to a well-formatted Excel file.

    The Excel file includes multiple sheets:
    - **Summary**: Overview and statistics
    - **Performance**: Daily index values and returns
    - **Compositions**: Daily constituent lists with weights
    - **Changes**: Composition change events

    Each sheet has:
    - Clean headers with formatting
    - Proper numeric formatting
    - Percentage formatting for returns
    - Color-coded rows for changes (green=entered, red=exited)
    """,
    responses={
        200: {"description": "Export successful"},
        400: {"model": ErrorResponse, "description": "Invalid request"},
        404: {"model": ErrorResponse, "description": "No data to export"},
        500: {"model": ErrorResponse, "description": "Export failed"},
    }
)
async def export_data(
        request: ExportDataRequest,
        service: ExportDep
) -> ExportDataResponse:
    """
    Export index data to Excel file.

    Args:
        request: Export request with date range and options
        service: Export service

    Returns:
        ExportDataResponse with file path and download URL
    """
    logger.info(f"Export request: {request.start_date} to {request.end_date}")

    try:
        response = service.export_to_excel(
            start_date=request.start_date,
            end_date=request.end_date,
            include_performance=request.include_performance,
            include_compositions=request.include_compositions,
            include_changes=request.include_changes
        )
        return response

    except DataNotFoundError as e:
        logger.warning(f"No data to export: {e.message}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=e.to_dict()
        )
    except ExportError as e:
        logger.error(f"Export error: {e.message}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.to_dict()
        )
    except StockIndexError as e:
        logger.error(f"Stock index error: {e.message}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=e.to_dict()
        )


# =============================================================================
# Download File Endpoint
# =============================================================================

@router.get(
    "/downloads/{filename}",
    summary="Download Exported File",
    description="Download a previously exported Excel file.",
    responses={
        200: {"description": "File download"},
        404: {"description": "File not found"},
    }
)
async def download_file(filename: str) -> FileResponse:
    """
    Download an exported file.

    Args:
        filename: Name of the file to download

    Returns:
        FileResponse for download
    """
    settings = get_settings()
    export_dir = Path(settings.export_dir)
    file_path = export_dir / filename

    # Security check - ensure file is within export directory
    try:
        file_path = file_path.resolve()
        export_dir = export_dir.resolve()

        if not str(file_path).startswith(str(export_dir)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": "ACCESS_DENIED", "message": "Access denied"}
            )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "INVALID_PATH", "message": "Invalid file path"}
        )

    # Check if file exists
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "FILE_NOT_FOUND",
                "message": f"File '{filename}' not found"
            }
        )

    # Check if it's a valid export file
    if not filename.endswith('.xlsx'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "INVALID_FILE_TYPE",
                "message": "Only Excel files can be downloaded"
            }
        )

    logger.info(f"Serving download: {filename}")

    return FileResponse(
        path=file_path,
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# =============================================================================
# List Exports Endpoint
# =============================================================================

@router.get(
    "/exports",
    summary="List Available Exports",
    description="List all available export files.",
    responses={
        200: {"description": "List of exports"},
    }
)
async def list_exports() -> dict:
    """
    List all available export files.

    Returns:
        Dictionary with list of export files
    """
    settings = get_settings()
    export_dir = Path(settings.export_dir)

    if not export_dir.exists():
        return {"exports": [], "count": 0}

    exports = []
    for file_path in export_dir.glob("*.xlsx"):
        stat = file_path.stat()
        exports.append({
            "filename": file_path.name,
            "size_bytes": stat.st_size,
            "created_at": stat.st_mtime,
            "download_url": f"/downloads/{file_path.name}"
        })

    # Sort by creation time, newest first
    exports.sort(key=lambda x: x["created_at"], reverse=True)

    return {
        "exports": exports,
        "count": len(exports)
    }


# =============================================================================
# Delete Export Endpoint
# =============================================================================

@router.delete(
    "/exports/{filename}",
    summary="Delete Export File",
    description="Delete a specific export file.",
    responses={
        200: {"description": "File deleted"},
        404: {"description": "File not found"},
    }
)
async def delete_export(filename: str) -> dict:
    """
    Delete an export file.

    Args:
        filename: Name of the file to delete

    Returns:
        Success message
    """
    settings = get_settings()
    export_dir = Path(settings.export_dir)
    file_path = export_dir / filename

    # Security check
    try:
        file_path = file_path.resolve()
        export_dir = export_dir.resolve()

        if not str(file_path).startswith(str(export_dir)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={"error": "ACCESS_DENIED", "message": "Access denied"}
            )
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": "INVALID_PATH", "message": "Invalid file path"}
        )

    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": "FILE_NOT_FOUND",
                "message": f"File '{filename}' not found"
            }
        )

    if not filename.endswith('.xlsx'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "INVALID_FILE_TYPE",
                "message": "Only Excel files can be deleted"
            }
        )

    try:
        file_path.unlink()
        logger.info(f"Deleted export file: {filename}")
        return {"message": f"File '{filename}' deleted successfully"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error": "DELETE_FAILED",
                "message": f"Failed to delete file: {str(e)}"
            }
        )


# =============================================================================
# Cleanup Old Exports Endpoint
# =============================================================================

@router.post(
    "/exports/cleanup",
    summary="Cleanup Old Exports",
    description="Delete export files older than specified days.",
    responses={
        200: {"description": "Cleanup completed"},
    }
)
async def cleanup_exports(
        service: ExportDep,
        days_to_keep: int = 7
) -> dict:
    """
    Clean up old export files.

    Args:
        service: Export service
        days_to_keep: Number of days to keep files (default: 7)

    Returns:
        Number of files deleted
    """
    if days_to_keep < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": "VALIDATION_ERROR",
                "message": "days_to_keep must be at least 1"
            }
        )

    deleted_count = service.cleanup_old_exports(days_to_keep=days_to_keep)

    return {
        "message": f"Cleanup completed",
        "files_deleted": deleted_count,
        "days_to_keep": days_to_keep
    }