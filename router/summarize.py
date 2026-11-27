from fastapi import APIRouter, Depends, status, HTTPException, Query, Request
from app.models.users import Users
from app.schemas.summary import SummaryCreate, SummaryResponse, SummaryUpdate
from app.models.summary import Summary
from app.services.summarizer import summarize_text, SummarizerServiceError
from typing import Annotated
from datetime import datetime, timezone
from app.rate_limit import limiter
from app.security import get_current_user
from sqlmodel import Session, select
from app.database import get_session

router = APIRouter(
    prefix="/summarize",
    tags=["Summary"]
)

@router.post("/", response_model=SummaryResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/minute;30/hour;100/day")
async def text_summary(request: Request,
                       summary: SummaryCreate,
                       session: Annotated[Session, Depends(get_session)],
                       user: Annotated[Users, Depends(get_current_user)]):
    try:
        llm_output = await summarize_text(
            text=summary.text,
            style=summary.style,
            max_words=summary.max_words
        )

    except SummarizerServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code or status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    word_count = len(llm_output.summary.split())

    summary_record = Summary(
        user_id=user.user_id,
        title=llm_output.title,
        summary=llm_output.summary,
        style=summary.style,
        word_count=word_count,
    )

    session.add(summary_record)
    session.commit()
    session.refresh(summary_record)

    return SummaryResponse.model_validate(summary_record)

@router.get("/", response_model=list[SummaryResponse])
def get_summaries(session: Annotated[Session, Depends(get_session)],
                  user: Annotated[Users, Depends(get_current_user)],
                  offset: int = Query(default=0, ge=0, description="Number of records to skip"),
                  limit: int = Query(default=10, ge=1, le=100, description="Max records to return"),
                  ):
    summaries = session.exec(select(Summary)
                             .order_by(Summary.created_at.desc()).
                             where(Summary.user_id == user.user_id).
                             offset(offset).
                             limit(limit)
                             ).all()
    if not summaries:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No summaries found"
        )

    return summaries


@router.get("/{summary_id}", response_model=SummaryResponse)
def get_summary(summary_id: int,
                session: Annotated[Session, Depends(get_session)],
                user: Annotated[Users, Depends(get_current_user)]):
    summary = session.exec(select(Summary).
                           where(Summary.summary_id == summary_id, Summary.user_id == user.user_id)).first()

    if not summary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Summary {summary_id} not found"
        )

    return summary

@router.delete("/{summary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_summary(summary_id: int,
                   session: Annotated[Session, Depends(get_session)],
                   user: Annotated[Users, Depends(get_current_user)]):
    summary = session.exec(select(Summary).
                           where(Summary.user_id == user.user_id, Summary.summary_id == summary_id)).first()

    if not summary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Summary does not exist"
        )

    session.delete(summary)
    session.commit()

    return status.HTTP_204_NO_CONTENT

@router.patch("/{summary_id}", response_model=SummaryResponse)
async def update_summaries(
        summary_payload: SummaryUpdate,
        summary_id: int,
        session: Annotated[Session, Depends(get_session)],
        user: Annotated[Users, Depends(get_current_user)],
):
    summary = session.exec(
        select(Summary).where(
            Summary.user_id == user.user_id,
            Summary.summary_id == summary_id,
            )
    ).first()

    if not summary:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Summary not found",
        )

    updates = summary_payload.model_dump(
        exclude_unset=True,
        exclude={"summary_id", "user_id"},
    )
    if not updates:
        return SummaryResponse.model_validate(summary)

    if summary_payload.text is not None:
        targeted_style = summary_payload.style or summary.style
        target_max_words = (
            summary_payload.max_words
            if summary_payload.max_words is not None
            else 50
        )
        try:
            llm_output = await summarize_text(
                text=summary_payload.text,
                style=targeted_style,
                max_words=target_max_words,
            )
        except SummarizerServiceError as exc:
            raise HTTPException(
                status_code=exc.status_code or status.HTTP_502_BAD_GATEWAY,
                detail=str(exc),
            ) from exc

        if getattr(llm_output, "title", None):
            summary.title = llm_output.title
        elif summary_payload.title is not None:
            summary.title = summary_payload.title
        summary.summary = llm_output.summary
        summary.style = targeted_style
        summary.word_count = len(llm_output.summary.split())
    else:
        summary.sqlmodel_update(updates)
    summary.updated_at = datetime.now(timezone.utc)
    session.add(summary)
    session.commit()
    session.refresh(summary)
    return SummaryResponse.model_validate(summary)








