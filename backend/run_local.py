"""Local demo database, isolated from Neon and the project's .env."""
import os
from pathlib import Path

if __name__ == "__main__":
    import uvicorn
    folder = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "classe3d"
    folder.mkdir(parents=True, exist_ok=True)
    os.environ["DATABASE_URL"] = "sqlite:///" + (folder / "demo.db").as_posix()
    os.environ.setdefault("P2_MODE", "http")
    from app.main import app
    from app.database.session import engine
    from app.database.base import Base
    Base.metadata.create_all(engine)
    uvicorn.run(app, host="127.0.0.1", port=8000)
