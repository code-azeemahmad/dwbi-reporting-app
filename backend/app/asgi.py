"""The application as a module-level variable, for hosts that cannot call a factory (Vercel)."""

from app.main import create_app

app = create_app()
