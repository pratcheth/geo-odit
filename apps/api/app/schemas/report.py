from pydantic import BaseModel


class ReportRegenerateResponse(BaseModel):
    status: str
    pdf_path: str
