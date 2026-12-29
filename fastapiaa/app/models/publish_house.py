
from typing import List

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
class PublishHouse(Base):
    __tablename__="publish_house"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(25))
    # 与Book模型的关系属性
    book_list: Mapped[List['Book']] = relationship(back_populates='publish_house')