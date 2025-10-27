from fastapi import FastAPI, Query
from pydantic import BaseModel
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder
from typing import Annotated
from pymongo import MongoClient
from bson import ObjectId

# MongoDB 연결 정보
client = MongoClient("mongodb://localhost:27017/")
db = client["friend_db"]
friends_collection = db["friends"]
print("MongoDB 연결 완료 및 컬렉션 설정 완료")


app = FastAPI()

# 친구 추가 시 요청으로 받을 데이터 구조 정의
class FriendCreate(BaseModel):
    name: str
    # 전화번호는 문자열로 받는 것이 더 일반적 (하이픈, 국가 코드 등)
    phone: str 
    sns: str

@app.post("/friends")
async def create_friends(friend: FriendCreate
):
    # friend는 이미 Pydantic 모델 객체로, 입력받은 name, phone, sns를 모두 포함하고 있다.
    # Pydantic 객체를 MongoDB 삽입용 딕셔너리(JSON/Python dict)로 변환
    friend_data = friend.model_dump()
    # friend_data는 {"name": "...", "phone": "...", "sns": "..."} 형태가 됨
    
    
    # insert_one() 결과 id 반환
    result = friends_collection.insert_one(friend_data)
    
    # ObjectId를 문자열로 변환하여 반환
    new_id = str(result.inserted_id)

    # FastAPI의 /docs (Swagger UI):

    #FastAPI를 사용하고 있다면, /docs 페이지에서 API를 실행(Try it out)했을 때, 응답(Response) 섹션에서 JSON 데이 터를 확인할 수 있다.
    return JSONResponse(jsonable_encoder({"message": "친구 등록 완료", "id": new_id}))


@app.get("/friends")
async def get_friends():
    
    # 1. MongoDB에서 모든 친구 데이터를 가져옴
    friends = list(friends_collection.find())
    
    # 2. 필수 작업: 각 친구 데이터의 '_id'를 문자열로 변환
    for friend in friends:
        friend['_id'] = str(friend['_id'])
    
    # 3. JSON 응답으로 반환0
    return JSONResponse(jsonable_encoder(friends))


@app.put("/friends/{friend_id}")
async def update_friend(friend_id: str, friend: FriendCreate):
    try:
        # 1. MongoDB의 ObjectId 형식으로 변환 (문자열 ID를 DB에서 인식 가능한 타입으로)
        object_id = ObjectId(friend_id)
    except Exception:
        # 유효하지 않은 ID 형식 처리
        return JSONResponse(status_code=400, content={"message": "유효하지 않은 ID 형식입니다."})    
    
    # 2. Pydantic 모을 MongoDB 업데이트에 사용할 딕셔너리로 변환
    update_data = friend.model_dump()
    
    # 3. MongdoDB 업데이트 실행
    # $set 연산자를 사용하여 제공된 필드만 업데이트
    result = friends_collection.update_one(
        {"_id": object_id},
        {"$set": update_data}
    )
    
    # 4. 업데이트 결과 확인 및 응답
    if result.matched_count == 0:
        # 해당 ID의 친구를 찾지 못한 경우
        return JSONResponse(status_code=404, content={"message": "수정할 대상을 찾을 수 없습니다."})
    
    # 성공 응답
    return JSONResponse(jsonable_encoder({"message": f"{friend_id} 친구 정보 수정 완료"}))


@app.delete("/friend/{friend_id}")
async def delete_friend(friend_id:str):
    try:
        # 1. 문자열 ID를 MongoDB의 ObjectId 형식으로 변환
        object_id = ObjectId(friend_id)
    except Exception:
        # 유효하지 않은 ID 형식 처리
        return JSONResponse(status_code=400, content={"message": "유효하지 않은 친구 ID 형식입니다."})

    # 2. MongoDB 삭제 실행
    result = friends_collection.delete_one({"_id": object_id})

    # 3. 삭제 결과 확인 및 응답
    if result.deleted_count == 0:
        # 해당 ID의 친구를 찾지 못한 경우
        return JSONResponse(status_code=404, content={"message": "삭제할 친구를 찾을 수 없습니다."})

    # 성공 응답
    return JSONResponse(jsonable_encoder({"message": f"{friend_id} 친구 정보 삭제 완료"}))


@app.get("/friend/search")
# 쿼리 파라미터 'name'을 필수로 받음. 예: /friends/search?name=김
async def search_friends_by_name(name: str = Query(..., description="검색할 친구 이름")):
    
    # 1. MongoDB $regex 연산자를 사용하여 이름 부분 일지 검색
    # 'i' 옵션은 대소문자를 구분하지 않음 (대부분의 경우 검색에 유리)
    search_query = {
        "name": {"$regex": name, "$options": "i"}
    }
    
    # 2. 검색 쿼리를 실행하고 결과를 리스트로 가져옴
    friends = list(friends_collection.find(search_query))
    
    # 3. 필수 작업: 각 친구 데이터의 '_id'를 문자열로 변환 (JSON 응답을 위해)
    for friend in friends:
        friend['_id'] = str(friend['_id'])
        
    # 4. JSON 응답으로 반환
    if not friends:
        # 검색 결과가 없을 경우 404를 반환할 수도 있지만,
        # 검색 결과 0개를 200 OK와 빈 리스트로 반환하는 것이 일반적
        return JSONResponse(jsonable_encoder([]))    
    
    return JSONResponse(jsonable_encoder(friends))
