from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List

from ..core.database import get_db
from ..models.novel import Novel
from ..models.chapter import Chapter
from ..models.character import Character
from ..models.volume import Volume
from ..schemas.search import SearchResult
from ..services.admin_service import admin_service
from ..schemas.admin import SystemConfigUpdate

router = APIRouter()

@router.get("/", response_model=List[SearchResult])
def search(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    results = []
    
    # 1. Search Novels
    novels = db.query(Novel).filter(
        or_(Novel.title.ilike(f"%{q}%"), Novel.synopsis.ilike(f"%{q}%"))
    ).limit(5).all()
    
    for n in novels:
        results.append(SearchResult(
            type="novel",
            id=n.id,
            title=n.title,
            novel_id=n.id,
            snippet=n.synopsis[:100] + "..." if n.synopsis else "",
            extra_info="小说"
        ))

    # 2. Search Chapters
    # Get config for chapter limit
    limit_config = admin_service.get_config(db, "search_chapter_limit")
    if not limit_config:
        # Create default
        admin_service.update_config(db, "search_chapter_limit", SystemConfigUpdate(value="5", description="搜索时每本小说默认只搜索最后N章"))
        limit_val = 5
    else:
        try:
            limit_val = int(limit_config.value)
        except:
            limit_val = 5

    # Find allowed chapter IDs (Last N chapters of each novel)
    all_novels = db.query(Novel.id).all()
    allowed_ids = []
    
    for (nid,) in all_novels:
         # Get last N chapters for this novel
         # Order by Volume order desc, then Chapter order desc
         ids = db.query(Chapter.id).join(Volume).filter(Volume.novel_id == nid)\
             .order_by(Volume.order.desc(), Chapter.order.desc())\
             .limit(limit_val).all()
         allowed_ids.extend([i[0] for i in ids])

    if allowed_ids:
        chapters = db.query(Chapter).join(Volume).filter(
            Chapter.id.in_(allowed_ids),
            or_(Chapter.title.ilike(f"%{q}%"), Chapter.content.ilike(f"%{q}%"))
        ).limit(5).all()
    else:
        chapters = []
    
    for c in chapters:
        # Need to fetch novel_id from volume
        # Assuming volume relationship is loaded or lazy loaded
        if c.volume and c.volume.novel_id:
            results.append(SearchResult(
                type="chapter",
                id=c.id,
                title=c.title,
                novel_id=c.volume.novel_id,
                snippet=c.content[:100] + "..." if c.content else "",
                extra_info=f"所属分卷: {c.volume.title}"
            ))

    # 3. Search Characters
    characters = db.query(Character).filter(
        or_(Character.name.ilike(f"%{q}%"), Character.description.ilike(f"%{q}%"), Character.role.ilike(f"%{q}%"))
    ).limit(5).all()
    
    for char in characters:
        results.append(SearchResult(
            type="character",
            id=char.id,
            title=char.name,
            novel_id=char.novel_id,
            snippet=char.description[:100] + "..." if char.description else "",
            extra_info=f"角色 ({char.role})"
        ))
        
    return results
