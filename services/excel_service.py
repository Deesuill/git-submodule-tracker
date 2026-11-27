from pathlib import Path
from openpyxl import load_workbook
from models.repository import Repository

class ExcelService:
    def __init__(self, file_path: str | Path):
        self.file_path = Path(file_path)

    def load_clients(self) -> list[Repository]:
        return self._load_repositories("Clients")

    def load_tracked_repositories(self) -> list[Repository]:
        return self._load_repositories("Tracked Repositories")

    def _load_repositories(self, sheet_name: str) -> list[Repository]:
        if not self.file_path.is_file():
            raise FileNotFoundError(f"Excel file not found: {self.file_path}")

        workbook = load_workbook(self.file_path, read_only=True, data_only=True)

        repositories = []
        try:
            if sheet_name not in workbook.sheetnames:
                raise ValueError(f"Worksheet not found: {sheet_name}")

            sheet = workbook[sheet_name]

            headers = next(sheet.iter_rows(min_row=1, max_row=1, max_col=3,values_only=True))

            if headers != ("Name", "SSH URL", "Enabled"):
                raise ValueError(f"Invalid column names in '{sheet_name}'")

            for row_number, row in enumerate(sheet.iter_rows(min_row=2, max_col=3, values_only=True,), start=2):
                name, ssh_url, enabled = row

                if all(value is None for value in row):
                    continue

                name = str(name or "").strip()
                ssh_url = str(ssh_url or "").strip()

                if not name or not ssh_url:
                    raise ValueError(f"Missing name or SSH URL in '{sheet_name}', row '{row_number}'")

                repository = Repository(name=name, ssh_url=ssh_url, enabled=self._parse_enabled(enabled))

                repositories.append(repository)
        finally:
            workbook.close()

        return repositories

    @staticmethod
    def _parse_enabled(value) -> bool:
        if isinstance(value, bool):
            return value

        normalised = str(value).strip().lower()

        if normalised in ("true", "yes", "1"):
            return True

        if normalised in ("false", "no", "0"):
            return False

        raise ValueError(f"Invalid Enabled value: {value}")