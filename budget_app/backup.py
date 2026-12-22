from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from .storage import DataStore


def create_backup(store: DataStore, output_directory: Path | None = None) -> Path:
    """원본을 그대로 두고 현재 저장 파일을 타임스탬프 ZIP으로 복사한다."""
    directory = output_directory or store.directory / "backups"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destination = directory / f"backup-{stamp}.zip"
    # x 모드: 동일한 이름의 파일이 있다면 절대로 덮어쓰지 않는다.
    archive = ZipFile(destination, mode="x", compression=ZIP_DEFLATED)
    try:
        with archive:
            for path in store.paths:
                archive.write(path, arcname=path.name)
        with ZipFile(destination) as saved:
            if saved.testzip() is not None:
                raise OSError("백업 ZIP 검증 실패")
    except BaseException:
        # 생성 도중 오류가 발생한 경우, 불완전한 새 백업만 제거한다.
        destination.unlink(missing_ok=True)
        raise
    return destination
