from datetime import datetime

from sqlalchemy import String, DECIMAL, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Book(Base):
    __tablename__="book"
    id: Mapped[int] = mapped_column(primary_key=True)
    bookname: Mapped[str] = mapped_column(String(25))
    author: Mapped[str] = mapped_column(String(25))
    price: Mapped[float] = mapped_column(DECIMAL(5,2))
    category: Mapped[str] = mapped_column(String(25))
    # 数据表中的外键字段
    # 注意事项：如果数据表中已经存在一些数据了，添加外键字段的时候默认设置为可以为空（nullable=True）；
    # 执行数据库迁移
    # 如果业务数据中必须要求该字段不能为空，在数据表中填充对应的外键数据；在把外键字段设置为不能为空（nullable=False）
    # 执行数据迁移
    publish_house_id: Mapped[int] = mapped_column(ForeignKey('publish_house.id'), index=True,nullable=False)
    # 关系属性 （不是数据表中真实存在的字段）
    # 作用：关联查询 通过一个数据对象.关系属性 获取 该数据对象关联的数据对象
    publish_house:Mapped['PublishHouse'] = relationship(back_populates='book_list')
    publish_date: Mapped[datetime] = mapped_column(nullable=True,default=datetime.now)

# 数据查询  场景：获取图书的时候 同时获取图书对应的出版社
# book=db.get(Book,1) ->ID为1的记录对应的Book对象  book.publish_house.name
# 数据查询 场景  获取出版社的时候 同时获取该出版社的所有图书
# ph = db.get(PublishHouse,1)  ph.book_list



