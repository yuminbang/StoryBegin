from fastapi import APIRouter
from . import novels, admin, volumes, chapters, characters, relationships, world, author_styles, prompts, search, materials, writing, techniques, image, auth, admin_users, licenses, desktop, agent_workflow, outlines, researcher, cool_points

router = APIRouter()

router.include_router(auth.router, prefix="/auth", tags=["auth"])
router.include_router(admin_users.router, prefix="/admin/users", tags=["admin-users"])
router.include_router(licenses.router, prefix="/admin/licenses", tags=["admin-licenses"])
router.include_router(desktop.router, prefix="/desktop", tags=["desktop"])

router.include_router(novels.router, prefix="/novels", tags=["novels"])
router.include_router(author_styles.router, prefix="/author-styles", tags=["author-styles"])
router.include_router(prompts.router, prefix="/prompts", tags=["prompts"])
router.include_router(admin.router, prefix="/admin", tags=["admin"])
router.include_router(volumes.router, prefix="/volumes", tags=["volumes"])
router.include_router(chapters.router, prefix="/chapters", tags=["chapters"])
router.include_router(characters.router, prefix="/characters", tags=["characters"])
router.include_router(relationships.router, prefix="/relationships", tags=["relationships"])
router.include_router(world.router, prefix="/worlds", tags=["worlds"])
router.include_router(search.router, prefix="/search", tags=["search"])
router.include_router(materials.router, prefix="/materials", tags=["materials"])
router.include_router(writing.router, prefix="/writing", tags=["writing"])
router.include_router(techniques.router, prefix="/techniques", tags=["techniques"])
router.include_router(image.router, prefix="/image", tags=["image"])

# Phase C Routes
router.include_router(outlines.router, tags=["outlines"])
router.include_router(researcher.router, tags=["researcher"])
router.include_router(cool_points.router, tags=["cool-points"])

# Register Agent Workflow Router
# 注意：agent_workflow.router 内部已经定义了 prefix="/agent/tasks"
# 但为了保持一致性，我们在这里不加 prefix，或者调整内部定义
router.include_router(agent_workflow.router)
