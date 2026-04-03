"""
Celery tasks (optional): run the same pipeline as Flask with Redis broker.
Start Redis, then: celery -A celery_app worker --loglevel=info
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from celery_app import celery_app
from processing import run_plagiarism_pipeline


def _get_flask_app():
    from app import create_app

    return create_app()


@celery_app.task(bind=True)
def run_plagiarism_task(self, job_id: str, document_id: int):
    app = _get_flask_app()
    with app.app_context():
        rid = run_plagiarism_pipeline(document_id, job_id, progress_cb=None)
        return {"report_id": rid}
