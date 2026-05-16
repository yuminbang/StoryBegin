from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from ..core.database import get_db
from ..schemas.admin import Tag, TagCreate, TagUpdate, AIModel, AIModelCreate, AIModelUpdate, SystemConfig, SystemConfigUpdate, AIModelAssign
from ..models.admin import AIModel as AIModelModel
from ..services.admin_service import admin_service
from ..core.security import get_current_active_user
from ..models.user import User

router = APIRouter()

# System Configs
@router.get("/configs", response_model=List[SystemConfig])
def get_configs(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return admin_service.get_configs(db, user_id=current_user.id)

@router.get("/configs/{key}", response_model=SystemConfig)
def get_config(key: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    config = admin_service.get_config(db, key, user_id=current_user.id)
    if not config:
        raise HTTPException(status_code=404, detail="Config not found")
    return config

@router.put("/configs/{key}", response_model=SystemConfig)
def update_config(key: str, config: SystemConfigUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    updated_config = admin_service.update_config(db, key, user_id=current_user.id, config_in=config)
    if not updated_config:
        raise HTTPException(status_code=400, detail="Failed to update config")
    return updated_config

# Tags
@router.get("/tags", response_model=List[Tag])
def get_tags(type: Optional[str] = Query(None), db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return admin_service.get_tags(db, user_id=current_user.id, type=type)

@router.post("/tags", response_model=Tag)
def create_tag(tag: TagCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return admin_service.create_tag(db, user_id=current_user.id, tag=tag)

@router.put("/tags/{tag_id}", response_model=Tag)
def update_tag(tag_id: str, tag: TagUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    updated_tag = admin_service.update_tag(db, tag_id, user_id=current_user.id, tag_in=tag)
    if not updated_tag:
        raise HTTPException(status_code=404, detail="Tag not found")
    return updated_tag

@router.delete("/tags/{tag_id}")
def delete_tag(tag_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    if not admin_service.delete_tag(db, tag_id, user_id=current_user.id):
        raise HTTPException(status_code=404, detail="Tag not found")
    return {"message": "Tag deleted"}

# Models
@router.get("/models", response_model=List[AIModel])
def get_models(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return admin_service.get_models(db, user_id=current_user.id)

@router.post("/models", response_model=AIModel)
def create_model(model: AIModelCreate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    return admin_service.create_model(db, user_id=current_user.id, model=model)

@router.put("/models/{model_id}", response_model=AIModel)
def update_model(model_id: str, model: AIModelUpdate, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    # Check for last active model constraint
    if model.is_active is False:
        current_model = db.query(AIModelModel).filter(AIModelModel.id == model_id, AIModelModel.user_id == current_user.id).first()
        if current_model and current_model.is_active:
            active_count = db.query(AIModelModel).filter(
                AIModelModel.is_active == True,
                AIModelModel.category == current_model.category,
                AIModelModel.user_id == current_user.id
            ).count()
            if active_count <= 1:
                raise HTTPException(status_code=400, detail=f"Cannot deactivate the only active {current_model.category} model. At least one {current_model.category} model must be active.")

    updated_model = admin_service.update_model(db, model_id, user_id=current_user.id, model_in=model)
    if not updated_model:
        raise HTTPException(status_code=404, detail="Model not found")
    return updated_model

@router.delete("/models/{model_id}")
def delete_model(model_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    # Check for last active model constraint
    current_model = db.query(AIModelModel).filter(AIModelModel.id == model_id, AIModelModel.user_id == current_user.id).first()
    if current_model and current_model.is_active:
        active_count = db.query(AIModelModel).filter(
            AIModelModel.is_active == True,
            AIModelModel.category == current_model.category,
            AIModelModel.user_id == current_user.id
        ).count()
        if active_count <= 1:
            raise HTTPException(status_code=400, detail=f"Cannot delete the only active {current_model.category} model. At least one {current_model.category} model must be active.")

    if not admin_service.delete_model(db, model_id, user_id=current_user.id):
        raise HTTPException(status_code=404, detail="Model not found")
    return {"message": "Model deleted"}

@router.post("/models/{model_id}/assign", response_model=AIModel)
def assign_model(
    model_id: str, 
    assign_data: AIModelAssign, 
    db: Session = Depends(get_db), 
    current_user: User = Depends(get_current_active_user)
):
    # 1. Get source model (must belong to current user, likely admin)
    source_model = db.query(AIModelModel).filter(AIModelModel.id == model_id, AIModelModel.user_id == current_user.id).first()
    if not source_model:
        raise HTTPException(status_code=404, detail="Source model not found")
        
    # 2. Check target user exists
    target_user = db.query(User).filter(User.id == assign_data.target_user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Target user not found")
        
    # 3. Create copy
    new_model = AIModelModel(
        name=source_model.name,
        alias=source_model.alias,
        base_url=source_model.base_url,
        api_key=source_model.api_key,
        temperature=source_model.temperature,
        top_p=source_model.top_p,
        max_tokens=source_model.max_tokens,
        enable_thinking=source_model.enable_thinking,
        category=source_model.category,
        is_active=False, # Don't activate automatically to avoid conflict with existing active models
        user_id=target_user.id
    )
    db.add(new_model)
    db.commit()
    db.refresh(new_model)
    return new_model
