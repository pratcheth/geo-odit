from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.project import Project
from app.models.user import User, PlanType
from app.schemas.project import ProjectCreate

PLAN_PROJECT_LIMITS = {
    PlanType.free: 1,
    PlanType.starter: 5,
    PlanType.pro: 20,
    PlanType.agency: 100,
}


async def create_project(db: AsyncSession, user: User, data: ProjectCreate) -> Project:
    count_query = select(func.count()).where(Project.user_id == user.id)
    result = await db.execute(count_query)
    count = result.scalar()

    limit = PLAN_PROJECT_LIMITS.get(user.plan, 1)
    if count >= limit:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Project limit reached ({limit} for {user.plan.value} plan). Upgrade to add more.",
        )

    project = Project(user_id=user.id, name=data.name, domain=data.domain)
    db.add(project)
    try:
        await db.commit()
        await db.refresh(project)
    except IntegrityError:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"You already have a project for domain '{data.domain}'.",
        )
    return project


async def list_projects(db: AsyncSession, user: User, limit: int = 50, offset: int = 0) -> list[Project]:
    result = await db.execute(
        select(Project).where(Project.user_id == user.id).order_by(Project.created_at.desc()).limit(limit).offset(offset)
    )
    return list(result.scalars().all())


async def get_project(db: AsyncSession, user: User, project_id: str) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.user_id == user.id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


async def delete_project(db: AsyncSession, user: User, project_id: str) -> None:
    project = await get_project(db, user, project_id)
    await db.delete(project)
    await db.commit()
