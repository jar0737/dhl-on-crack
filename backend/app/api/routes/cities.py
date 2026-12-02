from fastapi import APIRouter

from app.services.routing_service import CITIES

router = APIRouter()


@router.get("", response_model=list[str])
def list_cities():
    return sorted(CITIES)
