"""
数据库初始化脚本
创建初始数据
"""

from sqlalchemy.orm import Session
from app.database.database import engine, Base, SessionLocal
from app.models.models import User
from app.services.auth_service import get_password_hash


def init_db():
    """初始化数据库"""
    # 创建表
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    
    try:
        # 检查是否已有用户
        existing_user = db.query(User).first()
        
        if not existing_user:
            # 创建默认管理员用户
            admin_user = User(
                id="admin-00000000-0000-0000-0000-000000000001",
                email="admin@bidmaster.ai",
                username="admin",
                full_name="系统管理员",
                hashed_password=get_password_hash("admin123"),
                role="admin",
                is_active=True
            )
            db.add(admin_user)
            db.commit()
            print("Admin user created: admin@bidmaster.ai / admin123")
        else:
            print("Database already initialized")
    
    finally:
        db.close()


if __name__ == "__main__":
    print("Initializing database...")
    init_db()
    print("Database initialization complete!")
