import os
import shutil
from fastapi import FastAPI, Depends, UploadFile, File, Form, HTTPException, status
from sqlalchemy.orm import Session
from typing import Optional
import uuid

import models
import schemas
from database import engine, get_db

# 创建数据库表
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="PDF 管理系统 API", version="1.0.0")

UPLOAD_DIR = "uploads/pdf"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.post("/api/v1/admin/upload-document", response_model=schemas.DocumentOut)
async def upload_document(
    product_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    1. Upload (首次上传文件)
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 文件格式上传")

    # 生成安全的存储名称
    safe_filename = f"{uuid.uuid4().hex}_{file.filename}"
    file_path = os.path.join(UPLOAD_DIR, safe_filename)

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    file_size = os.path.getsize(file_path)

    # 存入数据库
    db_document = models.Document(
        product_id=product_id,
        file_name=file.filename, # 默认取原名为文件显示名
        original_filename=file.filename,
        file_size=file_size,
        file_url=file_path
    )
    db.add(db_document)
    db.commit()
    db.refresh(db_document)

    return db_document


@app.put("/api/v1/admin/edit-document/{document_id}", response_model=schemas.DocumentOut)
async def edit_document(
    document_id: int,
    document_in: schemas.DocumentUpdate,
    db: Session = Depends(get_db)
):
    """
    2. Edit (仅修改文件基本信息，不动物理文件)
    """
    db_document = db.query(models.Document).filter(models.Document.id == document_id).first()
    if not db_document:
        raise HTTPException(status_code=404, detail="未找到该文档")
    
    db_document.file_name = document_in.file_name
    if document_in.product_id is not None:
        db_document.product_id = document_in.product_id

    db.commit()
    db.refresh(db_document)
    return db_document


@app.put("/api/v1/admin/reupload-document/{document_id}", response_model=schemas.DocumentOut)
async def reupload_document(
    document_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    3. Reupload (重新上传/覆盖物理文件)
    """
    if not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="仅支持 PDF 文件格式上传")

    db_document = db.query(models.Document).filter(models.Document.id == document_id).first()
    if not db_document:
        raise HTTPException(status_code=404, detail="未找到该文档")

    # 1. 存入新文件
    safe_filename = f"{uuid.uuid4().hex}_{file.filename}"
    new_file_path = os.path.join(UPLOAD_DIR, safe_filename)
    with open(new_file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    new_file_size = os.path.getsize(new_file_path)

    # 2. 删除老文件
    if os.path.exists(db_document.file_url):
        try:
            os.remove(db_document.file_url)
        except Exception as e:
            # 在实际业务中可以打 logger
            pass
    
    # 3. 更新数据库内容
    db_document.file_url = new_file_path
    db_document.original_filename = file.filename
    db_document.file_size = new_file_size
    # updated_at 依靠 ORM 模型上的 onupdate 钩子自动更新

    db.commit()
    db.refresh(db_document)
    return db_document


@app.delete("/api/v1/admin/delete-document/{document_id}")
async def delete_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    """
    4. Delete (彻底删除该记录)
    """
    db_document = db.query(models.Document).filter(models.Document.id == document_id).first()
    if not db_document:
        raise HTTPException(status_code=404, detail="未找到该文档")

    # 1. 删除老物理文件
    if os.path.exists(db_document.file_url):
        try:
            os.remove(db_document.file_url)
        except Exception as e:
            pass

    # 2. 数据库删除
    db.delete(db_document)
    db.commit()

    return {"message": "操作成功，文件及记录已被删除"}
