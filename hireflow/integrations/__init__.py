# External services we connect to:
#   github.py → fetch repo stars/forks
#   brevo.py  → send emails

from hireflow.integrations.brevo import send_email
from hireflow.integrations.github import fetch_repo_metrics

__all__ = ["fetch_repo_metrics", "send_email"]
