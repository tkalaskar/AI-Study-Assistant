from fastapi import APIRouter, Depends

from app.api.dependencies import get_analytics_service
from app.schemas import UserFeedbackRequest, UserFeedbackResponse
from app.services.analytics_service import AnalyticsLoggingError

router = APIRouter(prefix="/api", tags=["feedback"])


@router.post("/feedback", response_model=UserFeedbackResponse)
def submit_feedback(
    request: UserFeedbackRequest,
    analytics_service=Depends(get_analytics_service),
) -> UserFeedbackResponse:
    try:
        feedback_id = analytics_service.log_user_feedback(
            document_id=request.document_id,
            rating=request.rating,
            comment=request.comment,
            conversation_id=request.conversation_id,
            message_id=request.message_id,
        )
    except AnalyticsLoggingError:
        return UserFeedbackResponse(feedback_id="", status="logging_failed")

    return UserFeedbackResponse(feedback_id=feedback_id)
