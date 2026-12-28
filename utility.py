from werkzeug.security import generate_password_hash, check_password_hash
from flask import request,session
from werkzeug.utils import secure_filename
import uuid
import os
from pathlib import Path
from datetime import datetime
from db import (
    check_admin,
    check_db,
    get_report_for_edit,
    store_founder,
    store_items,
    store_proof,
    store_user,
    update_user_report,
)
def check_user():
    session.clear()
    username=request.form["username"]
    password=request.form["password"]
    admin = check_admin(username)
    datas = check_db(username)
    if admin:
        db_password=admin.get("password")
        if check_password_hash(db_password,password):
            id = admin.get("id")
            name = admin.get("username")
            session["adminId"] = id
            session["adminName"] = name
            return "admin"
    elif datas:
        db_password=datas.get("password")
        if check_password_hash(db_password,password):
            id = datas.get("id")
            name = datas.get("name")
            session["id"] = id
            session["name"] = name
            return "user"
        else:
            return
    else:
        return
def register():
    username=request.form["username"]
    name=request.form["name"]
    password=request.form["password"]
    hashed_password = generate_password_hash(password)
    return store_user(username,name,hashed_password)

def item_form(form_type):
    if form_type not in ("lost","found"):
        return False
    item_name=request.form.get("item_name","").strip()
    description=request.form.get("description","").strip()
    verification_des=request.form.get("verification_description") or request.form.get("verfication_description","")
    lost_location=request.form.get("location","").strip()
    lost_date=request.form.get("date","")
    receiver_number=request.form.get("mobile_number","").strip()
    user_id = session.get("id")
    if not user_id or not item_name or not verification_des.strip() or not lost_location or not lost_date or not receiver_number:
        return False
    if len(item_name) > 200 or len(lost_location) > 400 or len(receiver_number) > 20:
        return False
    try:
        datetime.strptime(lost_date,"%Y-%m-%d")
    except ValueError:
        return False
    image_location=None
    image=request.files.get("image")
    if image and image.filename:
        filename=f"{uuid.uuid4()}_{secure_filename(image.filename)}"
        image.save(os.path.join("static/uploads",filename))
        image_location=f"uploads/{filename}"
    if form_type == "lost":
        result=store_items(user_id,item_name,description,verification_des,lost_location,lost_date,receiver_number,form_type,image_location)
        return result
    elif form_type == "found":
        result=store_items(user_id,item_name,description,verification_des,lost_location,lost_date,receiver_number,form_type,image_location)
        return result
def claim_details():
    proof=request.form.get("proof","").strip()
    item_id=request.form.get("item_id","")
    user_id=session.get("id")
    if not user_id:
        return "unauthenticated"
    if not proof or len(proof)>500 or not item_id.isdigit() or len(item_id)>10:
        return "invalid"
    item_id=int(item_id)
    if item_id > 2147483647:
        return "invalid"

    attachment=request.files.get("proof_file")
    proof_file: str | None=None
    proof_path: Path | None=None
    if attachment and attachment.filename:
        filename: str=secure_filename(attachment.filename)
        extension: str=os.path.splitext(filename)[1].lower()
        signatures={
            ".png":lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
            ".jpg":lambda data: data.startswith(b"\xff\xd8\xff"),
            ".jpeg":lambda data: data.startswith(b"\xff\xd8\xff"),
            ".gif":lambda data: data.startswith((b"GIF87a",b"GIF89a")),
            ".webp":lambda data: data.startswith(b"RIFF") and data[8:12] == b"WEBP",
            ".pdf":lambda data: data.startswith(b"%PDF-")
        }
        if extension not in signatures:
            return "invalid_file"
        attachment.stream.seek(0,os.SEEK_END)
        file_size=attachment.stream.tell()
        attachment.stream.seek(0)
        header=attachment.stream.read(12)
        attachment.stream.seek(0)
        if file_size == 0 or file_size > 8*1024*1024 or not signatures[extension](header):
            return "invalid_file"

        stored_filename=f"{uuid.uuid4().hex}{extension}"
        proof_file=stored_filename
        proof_dir=Path(__file__).resolve().parent / "instance" / "claim_proofs"
        os.makedirs(proof_dir,exist_ok=True)
        proof_path=proof_dir / stored_filename
        attachment.save(str(proof_path))

    try:
        result=store_proof(item_id,proof,user_id,proof_file)
        if result != "created" and proof_path and os.path.exists(proof_path):
            os.remove(proof_path)
        return result
    except Exception:
        if proof_path and os.path.exists(proof_path):
            os.remove(proof_path)
        raise
def founder():
    number=request.form.get("number","").strip()
    location=request.form.get("location","").strip()
    user_id=session.get("id")
    item_id=request.form.get("item_id","").strip()
    description=request.form.get("description","").strip()
    if not user_id:
        return "unauthenticated"
    if not number or not location or not description:
        return "invalid"
    if not item_id.isdigit() or len(item_id)>10:
        return "invalid"
    if len(location)>100 or len(number)>20 or len(description)>2000:
        return "invalid"
    return store_founder(user_id,int(item_id),number,location,description)
def edit_report_details(report_id):
    user_id=session.get("id")
    if not user_id:
        return "unauthenticated"

    item_name=request.form.get("item_name","").strip()
    description=request.form.get("description","").strip()
    verification_description=request.form.get("verification_description","").strip()
    location=request.form.get("location","").strip()
    date=request.form.get("date","").strip()
    number=request.form.get("mobile_number","").strip()

    if not str(report_id).isdigit() or not item_name or not verification_description:
        return "invalid"
    if not location or not date or not number:
        return "invalid"
    if len(item_name)>200 or len(location)>400 or len(number)>20:
        return "invalid"
    try:
        datetime.strptime(date,"%Y-%m-%d")
    except ValueError:
        return "invalid"

    report=get_report_for_edit(report_id,user_id)
    if not report:
        return "missing"
    if report["approval_status"] not in ("pending","approved"):
        return "not_editable"
    if report["lifecycle_status"] not in ("active",None):
        return "not_editable"

    new_image_location=None
    new_image_path=None
    image=request.files.get("image")
    if image and image.filename:
        filename=secure_filename(image.filename)
        extension=os.path.splitext(filename)[1].lower()
        allowed={
            ".png":b"\x89PNG\r\n\x1a\n",
            ".jpg":b"\xff\xd8\xff",
            ".jpeg":b"\xff\xd8\xff",
            ".gif":(b"GIF87a",b"GIF89a"),
            ".webp":b"RIFF"
        }
        if extension not in allowed:
            return "invalid_file"
        image.stream.seek(0,os.SEEK_END)
        file_size=image.stream.tell()
        image.stream.seek(0)
        header=image.stream.read(12)
        image.stream.seek(0)
        signature=allowed[extension]
        valid_signature=(header.startswith(signature) if isinstance(signature,bytes)
                         else header.startswith(signature))
        if extension==".webp":
            valid_signature=header.startswith(b"RIFF") and header[8:12]==b"WEBP"
        if file_size==0 or file_size>8*1024*1024 or not valid_signature:
            return "invalid_file"

        stored_filename=f"{uuid.uuid4()}_{filename}"
        upload_dir=Path("static/uploads")
        os.makedirs(upload_dir,exist_ok=True)
        new_image_path=upload_dir/stored_filename
        new_image_location=f"uploads/{stored_filename}"
        image.save(str(new_image_path))

    try:
        result=update_user_report(report_id,user_id,item_name,description,
                                  verification_description,location,date,number,
                                  new_image_location)
        if result!="updated" and new_image_path and os.path.exists(new_image_path):
            os.remove(new_image_path)
        return result
    except Exception:
        if new_image_path and os.path.exists(new_image_path):
            os.remove(new_image_path)
        raise
