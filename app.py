from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel
from typing import Optional
import os
import jwt
from datetime import datetime, timedelta
from dotenv import load_dotenv
from sqlalchemy.orm import Session  # <<— NEW

from database import init_db, get_db
from models import ChatMessage, FileMetadata, User, Conversation
from chatbot import ChatbotEngine
from file_organizer import FileOrganizer

# ---------- CONFIG .env ----------
load_dotenv(dotenv_path="../.env")

api_key = os.getenv("OPENAI_API_KEY")
if not api_key:
    print("OPENAI_API_KEY absente (voir .env)")

app = FastAPI(title="Student Companion Chatbot")

# ---------- SECURITY ----------
SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-in-production")
security = HTTPBearer()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- APP STATE ----------
init_db()
chatbot = ChatbotEngine(api_key=api_key)
file_organizer = FileOrganizer()

# ---------- MODELS ----------
class UserRegister(BaseModel):
    username: str
    email: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

class ConversationCreate(BaseModel):
    title: str
    context: str

class ChatRequest(BaseModel):
    conversation_id: int
    message: str

class ConversationUpdate(BaseModel):
    title: Optional[str] = None
    is_active: Optional[bool] = None

# ---------- JWT ----------
def create_token(user_id: int) -> str:
    payload = {"user_id": user_id, "exp": datetime.utcnow() + timedelta(days=7)}
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
        return payload["user_id"]
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")

# ---------- API ROUTES ----------
@app.post("/api/register")
async def register(user_data: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(
        (User.username == user_data.username) | (User.email == user_data.email)
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username or email already exists")

    user = User(username=user_data.username, email=user_data.email)
    user.set_password(user_data.password)
    db.add(user); db.commit(); db.refresh(user)

    token = create_token(user.id)
    return {"success": True, "token": token,
            "user": {"id": user.id, "username": user.username, "email": user.email}}

@app.post("/api/login")
async def login(credentials: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == credentials.username).first()
    if not user or not user.check_password(credentials.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    user.last_login = datetime.utcnow()
    db.commit()

    token = create_token(user.id)
    return {"success": True, "token": token,
            "user": {"id": user.id, "username": user.username, "email": user.email}}

@app.get("/api/me")
async def get_current_user(user_id: int = Depends(verify_token), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return {"success": True,
            "user": {"id": user.id, "username": user.username, "email": user.email,
                     "created_at": user.created_at.isoformat()}}

@app.post("/api/conversations")
async def create_conversation(
    conv_data: ConversationCreate,
    user_id: int = Depends(verify_token),
    db: Session = Depends(get_db)
):
    conversation = Conversation(user_id=user_id, title=conv_data.title, context=conv_data.context)
    db.add(conversation); db.commit(); db.refresh(conversation)
    return {"success": True,
            "conversation": {"id": conversation.id, "title": conversation.title,
                             "context": conversation.context,
                             "created_at": conversation.created_at.isoformat(),
                             "message_count": 0}}

@app.get("/api/conversations")
async def get_conversations(
    context: Optional[str] = None,
    user_id: int = Depends(verify_token),
    db: Session = Depends(get_db)
):
    query = db.query(Conversation).filter(Conversation.user_id == user_id, Conversation.is_active == True)
    if context:
        query = query.filter(Conversation.context == context)
    conversations = query.order_by(Conversation.updated_at.desc()).all()
    return {"success": True,
            "conversations": [{
                "id": conv.id, "title": conv.title, "context": conv.context,
                "created_at": conv.created_at.isoformat(),
                "updated_at": conv.updated_at.isoformat(),
                "message_count": len(conv.messages)
            } for conv in conversations]}

@app.get("/api/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: int,
    user_id: int = Depends(verify_token),
    db: Session = Depends(get_db)
):
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id, Conversation.user_id == user_id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"success": True,
            "conversation": {"id": conversation.id, "title": conversation.title,
                             "context": conversation.context,
                             "created_at": conversation.created_at.isoformat(),
                             "messages": [{"role": m.role, "content": m.content,
                                           "timestamp": m.timestamp.isoformat()}
                                          for m in conversation.messages]}}

@app.patch("/api/conversations/{conversation_id}")
async def update_conversation(
    conversation_id: int,
    update_data: ConversationUpdate,
    user_id: int = Depends(verify_token),
    db: Session = Depends(get_db)
):
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id, Conversation.user_id == user_id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if update_data.title:
        conversation.title = update_data.title
    if update_data.is_active is not None:
        conversation.is_active = update_data.is_active
    conversation.updated_at = datetime.utcnow()
    db.commit()
    return {"success": True, "message": "Conversation updated"}

@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: int,
    user_id: int = Depends(verify_token),
    db: Session = Depends(get_db)
):
    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id, Conversation.user_id == user_id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    conversation.is_active = False
    db.commit()
    return {"success": True, "message": "Conversation deleted"}

@app.post("/api/chat")
async def chat(
    request: ChatRequest,
    user_id: int = Depends(verify_token),
    db: Session = Depends(get_db)
):
    conversation = db.query(Conversation).filter(
        Conversation.id == request.conversation_id, Conversation.user_id == user_id
    ).first()
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")

    history = [{"role": msg.role, "content": msg.content} for msg in conversation.messages[-6:]]
    response = chatbot.generate_response(message=request.message, history=history, context=conversation.context)

    user_msg = ChatMessage(conversation_id=conversation.id, role="user", content=request.message)
    assistant_msg = ChatMessage(conversation_id=conversation.id, role="assistant", content=response)
    db.add(user_msg); db.add(assistant_msg)

    conversation.updated_at = datetime.utcnow()
    if len(conversation.messages) == 0:
        conversation.title = request.message[:50] + ("..." if len(request.message) > 50 else "")
    db.commit()

    return {"success": True, "response": response, "suggestions": chatbot.get_suggestions(request.message)}

@app.get("/api/stats")
async def get_stats(user_id: int = Depends(verify_token), db: Session = Depends(get_db)):
    total_conversations = db.query(Conversation).filter(
        Conversation.user_id == user_id, Conversation.is_active == True
    ).count()
    personal_convs = db.query(Conversation).filter(
        Conversation.user_id == user_id, Conversation.context == "personal", Conversation.is_active == True
    ).count()
    professional_convs = db.query(Conversation).filter(
        Conversation.user_id == user_id, Conversation.context == "professional", Conversation.is_active == True
    ).count()
    personal_files = db.query(FileMetadata).filter(
        FileMetadata.user_id == user_id, FileMetadata.category == "personal"
    ).count()
    professional_files = db.query(FileMetadata).filter(
        FileMetadata.user_id == user_id, FileMetadata.category == "professional"
    ).count()
    return {"success": True,
            "stats": {"total_conversations": total_conversations,
                      "personal_conversations": personal_convs,
                      "professional_conversations": professional_convs,
                      "personal_files": personal_files,
                      "professional_files": professional_files}
            }

# ---------- SERVE backend/index.html ----------
BASE_DIR = os.path.dirname(__file__)
BACKEND_INDEX = os.path.join(BASE_DIR, "index.html")

@app.get("/", include_in_schema=False)
async def root():
    if os.path.exists(BACKEND_INDEX):
        return FileResponse(BACKEND_INDEX)
    return HTMLResponse("<h1>index.html introuvable dans backend/</h1>", status_code=404)

# ---------- MAIN ----------
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
