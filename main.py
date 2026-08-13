from datetime import datetime, timezone
from typing import Optional

from fastapi import FastAPI, Depends, Query, Request, HTTPException

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from database import engine, Base, get_db
from models import Classroom, Student

from schemas import StudentCreate, StudentUpdate, StudentResponse, APIResponse

# =========================================================
# CREATE TABLE
# =========================================================

Base.metadata.create_all(bind=engine)


# =========================================================
# FASTAPI
# =========================================================

app = FastAPI(
    title="Training Center Student Management API",
    description="RESTful API quản lý sinh viên",
    version="1.0.0"
)


# =========================================================
# HELPER RESPONSE
# =========================================================

def make_response(
    status_code: int,
    message: str,
    data=None,
    error=None,
    path: str = ""
):

    timestamp = datetime.now(
        timezone.utc
    ).isoformat().replace("+00:00", "Z")

    return {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": timestamp,
        "path": path
    }


# =========================================================
# GLOBAL EXCEPTION HANDLER
# =========================================================

@app.exception_handler(HTTPException)
async def http_exception_handler(
    request: Request,
    exc: HTTPException
):

    return JSONResponse(
        status_code=exc.status_code,
        content=make_response(
            status_code=exc.status_code,
            message=str(exc.detail),
            data=None,
            error={
                "type": "HTTPException",
                "detail": exc.detail
            },
            path=request.url.path
        )
    )


# =========================================================
# VALIDATION ERROR HANDLER
# =========================================================

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
):

    errors = []

    for error in exc.errors():
        errors.append({
            "field": ".".join(
                str(x) for x in error["loc"]
            ),
            "message": error["msg"]
        })

    return JSONResponse(
        status_code=422,
        content=make_response(
            status_code=422,
            message="Dữ liệu đầu vào không hợp lệ",
            data=None,
            error=errors,
            path=request.url.path
        )
    )


# =========================================================
# DATABASE ERROR HANDLER
# =========================================================

@app.exception_handler(IntegrityError)
async def integrity_error_handler(
    request: Request,
    exc: IntegrityError
):

    return JSONResponse(
        status_code=409,
        content=make_response(
            status_code=409,
            message="Dữ liệu bị trùng hoặc vi phạm ràng buộc cơ sở dữ liệu",
            data=None,
            error={
                "type": "IntegrityError"
            },
            path=request.url.path
        )
    )


# =========================================================
# ROOT
# =========================================================

@app.get("/")
def root(request: Request):

    return make_response(
        status_code=200,
        message="Student Management API đang hoạt động",
        data={
            "docs": "/docs"
        },
        path=request.url.path
    )


# =========================================================
# GET /students
# =========================================================

@app.get("/students")
def get_students(
    request: Request,
    keyword: Optional[str] = Query(
        default=None,
        description="Tìm theo mã, tên hoặc email"
    ),
    class_id: Optional[int] = Query(
        default=None,
        ge=1
    ),
    db: Session = Depends(get_db)
):

    query = (
        db.query(Student)
        .options(
            joinedload(Student.classroom)
        )
    )

    # -----------------------------------------------------
    # SEARCH
    # -----------------------------------------------------

    if keyword:
        keyword = keyword.strip()

        query = query.filter(
            or_(
                Student.student_code.ilike(
                    f"%{keyword}%"
                ),
                Student.full_name.ilike(
                    f"%{keyword}%"
                ),
                Student.email.ilike(
                    f"%{keyword}%"
                )
            )
        )

    # -----------------------------------------------------
    # FILTER CLASS
    # -----------------------------------------------------

    if class_id is not None:
        query = query.filter(
            Student.class_id == class_id
        )

    students = query.all()

    data = [
        StudentResponse.model_validate(student).model_dump(
            mode="json"
        )
        for student in students
    ]

    return make_response(
        status_code=200,
        message="Lấy danh sách sinh viên thành công",
        data=data,
        path=request.url.path
    )


# =========================================================
# GET /students/{student_id}
# =========================================================

@app.get("/students/{student_id}")
def get_student(
    student_id: int,
    request: Request,
    db: Session = Depends(get_db)
):

    student = (
        db.query(Student)
        .options(
            joinedload(Student.classroom)
        )
        .filter(
            Student.id == student_id
        )
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy sinh viên"
        )

    data = StudentResponse.model_validate(
        student
    ).model_dump(
        mode="json"
    )

    return make_response(
        status_code=200,
        message="Lấy thông tin sinh viên thành công",
        data=data,
        path=request.url.path
    )


# =========================================================
# POST /students
# =========================================================

@app.post(
    "/students",
    status_code=201
)
def create_student(
    student_data: StudentCreate,
    request: Request,
    db: Session = Depends(get_db)
):

    # -----------------------------------------------------
    # 1. KIỂM TRA CLASS
    # -----------------------------------------------------

    classroom = (
        db.query(Classroom)
        .filter(
            Classroom.id == student_data.class_id
        )
        .first()
    )

    if not classroom:
        raise HTTPException(
            status_code=404,
            detail="Lớp học không tồn tại"
        )

    # -----------------------------------------------------
    # 2. KIỂM TRA STATUS
    # -----------------------------------------------------

    if classroom.status != "active":
        raise HTTPException(
            status_code=400,
            detail="Lớp học hiện không hoạt động"
        )

    # -----------------------------------------------------
    # 3. KIỂM TRA SỐ LƯỢNG SINH VIÊN
    # -----------------------------------------------------

    current_count = (
        db.query(Student)
        .filter(
            Student.class_id == classroom.id
        )
        .count()
    )

    if current_count >= classroom.max_students:
        raise HTTPException(
            status_code=400,
            detail="Lớp học đã đủ số lượng sinh viên"
        )

    # -----------------------------------------------------
    # 4. KIỂM TRA TRÙNG STUDENT CODE
    # -----------------------------------------------------

    existing_code = (
        db.query(Student)
        .filter(
            Student.student_code
            == student_data.student_code
        )
        .first()
    )

    if existing_code:
        raise HTTPException(
            status_code=409,
            detail="Mã sinh viên đã tồn tại"
        )

    # -----------------------------------------------------
    # 5. KIỂM TRA TRÙNG EMAIL
    # -----------------------------------------------------

    existing_email = (
        db.query(Student)
        .filter(
            Student.email
            == student_data.email
        )
        .first()
    )

    if existing_email:
        raise HTTPException(
            status_code=409,
            detail="Email đã tồn tại"
        )

    # -----------------------------------------------------
    # 6. CREATE
    # -----------------------------------------------------

    new_student = Student(
        student_code=student_data.student_code,
        full_name=student_data.full_name,
        email=str(student_data.email),
        age=student_data.age,
        gender=student_data.gender.value,
        class_id=student_data.class_id
    )

    db.add(new_student)

    # -----------------------------------------------------
    # 7. COMMIT
    # -----------------------------------------------------

    db.commit()

    # -----------------------------------------------------
    # 8. REFRESH
    # -----------------------------------------------------

    db.refresh(new_student)

    # Load classroom
    new_student = (
        db.query(Student)
        .options(
            joinedload(Student.classroom)
        )
        .filter(
            Student.id == new_student.id
        )
        .first()
    )

    data = StudentResponse.model_validate(
        new_student
    ).model_dump(
        mode="json"
    )

    return make_response(
        status_code=201,
        message="Thêm sinh viên thành công",
        data=data,
        path=request.url.path
    )


# =========================================================
# PUT /students/{student_id}
# =========================================================

@app.put("/students/{student_id}")
def update_student(
    student_id: int,
    student_data: StudentUpdate,
    request: Request,
    db: Session = Depends(get_db)
):

    # -----------------------------------------------------
    # 1. KIỂM TRA STUDENT
    # -----------------------------------------------------

    student = (
        db.query(Student)
        .filter(
            Student.id == student_id
        )
        .first()
    )

    if not student:
        raise HTTPException(
            status_code=404,
            detail="Không tìm thấy sinh viên"
        )

    update_data = student_data.model_dump(
        exclude_unset=True
    )

    # -----------------------------------------------------
    # 2. KIỂM TRA STUDENT CODE
    # -----------------------------------------------------

    if "student_code" in update_data:

        duplicate_code = (
            db.query(Student)
            .filter(
                Student.student_code
                == update_data["student_code"],
                Student.id != student_id
            )
            .first()
        )

        if duplicate_code:
            raise HTTPException(
                status_code=409,
                detail="Mã sinh viên đã tồn tại"
            )

    # -----------------------------------------------------
    # 3. KIỂM TRA EMAIL
    # -----------------------------------------------------

    if "email" in update_data:

        duplicate_email = (
            db.query(Student)
            .filter(
                Student.email
                == str(update_data["email"]),
                Student.id != student_id
            )
            .first()
        )

        if duplicate_email:
            raise HTTPException(
                status_code=409,
                detail="Email đã tồn tại"
            )

    # -----------------------------------------------------
    # 4. KIỂM TRA CHUYỂN LỚP
    # -----------------------------------------------------

    if "class_id" in update_data:

        new_class_id = update_data["class_id"]

        # Nếu thực sự chuyển sang lớp khác
        if new_class_id != student.class_id:

            new_class = (
                db.query(Classroom)
                .filter(
                    Classroom.id == new_class_id
                )
                .first()
            )

            # Lớp không tồn tại
            if not new_class:
                raise HTTPException(
                    status_code=404,
                    detail="Lớp học mới không tồn tại"
                )

            # Lớp không active
            if new_class.status != "active":
                raise HTTPException(
                    status_code=400,
                    detail="Lớp học mới không hoạt động"
                )

            # Kiểm tra capacity
            current_count = (
                db.query(Student)
                .filter(
                    Student.class_id == new_class_id
                )
                .count()
            )

            if current_count >= new_class.max_students:
                raise HTTPException(
                    status_code=400,
                    detail="Lớp học mới đã đủ số lượng sinh viên"
                )

    # -----------------------------------------------------
    # 5. UPDATE
    # -----------------------------------------------------

    for field, value in update_data.items():

        if field == "email":
            value = str(value)

        if field == "gender":
            value = value.value

        setattr(
            student,
            field,
            value
        )

    # -----------------------------------------------------
    # 6. COMMIT
    # -----------------------------------------------------

    db.commit()

    # -----------------------------------------------------
    # 7. REFRESH
    # -----------------------------------------------------

    db.refresh(student)

    # Load classroom
    student = (
        db.query(Student)
        .options(
            joinedload(Student.classroom)
        )
        .filter(
            Student.id == student_id
        )
        .first()
    )

    data = StudentResponse.model_validate(
        student
    ).model_dump(
        mode="json"
    )

    return make_response(
        status_code=200,
        message="Cập nhật sinh viên thành công",
        data=data,
        path=request.url.path
    )