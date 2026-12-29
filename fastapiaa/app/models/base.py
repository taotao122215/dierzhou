from datetime import datetime

from sqlalchemy.orm import DeclarativeBase, Mapped,mapped_column
from sqlalchemy import func, DateTime


class Base(DeclarativeBase):
    create_time: Mapped[datetime] = mapped_column(
    DateTime, insert_default=func.now(), comment="创建时间")
    update_time: Mapped[datetime] = mapped_column(
    DateTime, insert_default=func.now(), onupdate=func.now(), comment="修改时间")