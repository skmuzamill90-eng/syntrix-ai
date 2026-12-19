from app.core.database import DatabaseSession
from typing import Optional

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.core.database import get_db
from app.services.analytics_service import get_analytics_summary
from app.services.wordcloud_service import get_wordcloud_and_topics

router = APIRouter(prefix="/analytics", tags=["Analytics & Topics"])


@router.get("/summary")
def analytics_summary(user=Depends(get_current_user), conn: DatabaseSession = Depends(get_db)):
    return get_analytics_summary(conn)


@router.get("/wordcloud")
def wordcloud_and_topics(
    mine_name: Optional[str] = None,
    financial_year: Optional[str] = None,
    category: Optional[str] = None,
    document_id: Optional[int] = None,
    user=Depends(get_current_user),
    conn: DatabaseSession = Depends(get_db),
):
    return get_wordcloud_and_topics(
        conn=conn,
        mine_name=mine_name,
        financial_year=financial_year,
        category=category,
        document_id=document_id,
    )
