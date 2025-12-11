# db_manager.py

import json
from typing import List, Optional
import psycopg2
from psycopg2.extras import RealDictCursor
from core_models import Agent, AgentConfig, Message

# ============================================================
# DDL (PostgreSQL 테이블 생성 스크립트)
# ============================================================
DDL_SCRIPT = """
-- 사용자 테이블
CREATE TABLE IF NOT EXISTS users (
    user_id VARCHAR(100) PRIMARY KEY,
    user_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 에이전트 테이블
CREATE TABLE IF NOT EXISTS agents (
    agent_id UUID PRIMARY KEY,
    user_id VARCHAR(100) NOT NULL,
    name VARCHAR(200) NOT NULL,
    type VARCHAR(50) NOT NULL,
    type_display VARCHAR(100) NOT NULL,
    config JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- 대화 세션 테이블
CREATE TABLE IF NOT EXISTS chat_sessions (
    session_id UUID PRIMARY KEY,
    agent_id UUID NOT NULL,
    user_id VARCHAR(100) NOT NULL,
    started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (agent_id) REFERENCES agents(agent_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- 메시지 테이블
CREATE TABLE IF NOT EXISTS messages (
    message_id UUID PRIMARY KEY,
    session_id UUID NOT NULL,
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES chat_sessions(session_id) ON DELETE CASCADE
);

-- 인덱스 생성
CREATE INDEX IF NOT EXISTS idx_agents_user_id ON agents(user_id);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_agent_id ON chat_sessions(agent_id);
CREATE INDEX IF NOT EXISTS idx_messages_session_id ON messages(session_id);
"""


# ============================================================
# 데이터베이스 관리자
# ============================================================
class DatabaseManager:
    """PostgreSQL 데이터베이스 관리"""
    
    def __init__(self, host='localhost', port=5432, database='agent_db', 
                 user='postgres', password='postgres'):
        self.conn_params = {
            'host': host,
            'port': port,
            'database': database,
            'user': user,
            'password': password
        }
        self.conn = None
    
    def connect(self):
        """데이터베이스 연결"""
        try:
            self.conn = psycopg2.connect(**self.conn_params)
            print("✅ DB 연결 성공")
            return True
        except Exception as e:
            print(f"❌ DB 연결 실패: {e}")
            return False
    
    def disconnect(self):
        """연결 종료"""
        if self.conn:
            self.conn.close()
            print("✅ DB 연결 종료")
    
    def init_database(self):
        """데이터베이스 초기화 (테이블 생성)"""
        try:
            with self.conn.cursor() as cur:
                cur.execute(DDL_SCRIPT)
                self.conn.commit()
            print("✅ 데이터베이스 초기화 완료 (테이블 생성)")
            return True
        except Exception as e:
            print(f"❌ DB 초기화 실패: {e}")
            if self.conn:
                self.conn.rollback()
            return False
    
    def create_user(self, user_id: str, user_name: str):
        """사용자 생성"""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO users (user_id, user_name) VALUES (%s, %s) ON CONFLICT (user_id) DO NOTHING",
                    (user_id, user_name)
                )
                
                row_cnt = cur.rowcount
                self.conn.commit()
                
                if row_cnt > 0:
                    print(f"✅  사용자 생성 완료: {user_name} (ID: {user_id})") 
                    return True
                else:
                    print(f"⚠️  사용자 이미 존재: {user_name} (ID: {user_id})")
                    return False
                    
            return True
        except Exception as e:
            print(f"❌ 사용자 생성 실패: {e}")
            if self.conn:
                self.conn.rollback()
            return False
    
    def create_agent(self, agent: Agent):
        """에이전트 저장"""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO agents (agent_id, user_id, name, type, type_display, config, created_at)
                    VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s)
                    """,
                    (agent.id, agent.user_id, agent.name, agent.type, 
                     agent.type_display, json.dumps(agent.config.to_dict()), agent.created_at)
                )
                self.conn.commit()
            return True
        except Exception as e:
            print(f"❌ 에이전트 저장 실패: {e}")
            if self.conn:
                self.conn.rollback()
            return False
    
    def _convert_row_to_agent(self, row: dict) -> Agent:
        """DB Row를 Agent 객체로 변환"""
        config = AgentConfig(**row['config'])
        return Agent(
            id=str(row['agent_id']),
            name=row['name'],
            type=row['type'],
            type_display=row['type_display'],
            config=config,
            created_at=row['created_at'].strftime('%Y-%m-%d %H:%M:%S'),
            user_id=row['user_id']
        )
    
    def get_user_agents(self, user_id: str) -> List[Agent]:
        """사용자의 에이전트 목록 조회"""
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM agents WHERE user_id = %s ORDER BY created_at DESC",
                    (user_id,)
                )
                rows = cur.fetchall()
                
                return [self._convert_row_to_agent(row) for row in rows]
        except Exception as e:
            print(f"❌ 에이전트 조회 실패: {e}")
            return []
    
    def get_agent_by_id(self, agent_id: str) -> Optional[Agent]:
        """에이전트 ID로 조회"""
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM agents WHERE agent_id = %s",
                    (agent_id,)
                )
                row = cur.fetchone()
                
                if row:
                    return self._convert_row_to_agent(row)
                return None
        except Exception as e:
            print(f"❌ 에이전트 조회 실패: {e}")
            return None
    
    def create_chat_session(self, session_id: str, agent_id: str, user_id: str):
        """채팅 세션 생성"""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO chat_sessions (session_id, agent_id, user_id) VALUES (%s, %s, %s)",
                    (session_id, agent_id, user_id)
                )
                self.conn.commit()
            return True
        except Exception as e:
            print(f"❌ 세션 생성 실패: {e}")
            if self.conn:
                self.conn.rollback()
            return False
    
    def save_message(self, message: Message):
        """메시지 저장"""
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO messages (message_id, session_id, role, content) VALUES (%s, %s, %s, %s)",
                    (message.id, message.session_id, message.role, message.content)
                )
                self.conn.commit()
            return True
        except Exception as e:
            print(f"❌ 메시지 저장 실패: {e}")
            if self.conn:
                self.conn.rollback()
            return False
    
    def get_session_messages(self, session_id: str) -> List[Message]:
        """세션의 메시지 목록 조회"""
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM messages WHERE session_id = %s ORDER BY created_at ASC",
                    (session_id,)
                )
                rows = cur.fetchall()
                
                messages = []
                for row in rows:
                    message = Message(
                        id=str(row['message_id']),
                        session_id=str(row['session_id']),
                        role=row['role'],
                        content=row['content'],
                        created_at=row['created_at'].strftime('%Y-%m-%d %H:%M:%S')
                    )
                    messages.append(message)
                return messages
        except Exception as e:
            print(f"❌ 메시지 조회 실패: {e}")
            return []
        
    def delete_agent(self, agent_id: str):
        """에이전트 삭제"""
        print("🤖 에이전트 삭제")
        
        try:
            with self.conn.cursor() as cur:
                cur.execute(
                    "DELETE FROM agents WHERE agent_id = %s",
                    (agent_id,)
                )
                rows_deleted = cur.rowcount
                self.conn.commit()
                
                if rows_deleted > 0:
                    print(f"✅ 에이전트 (ID: {agent_id}) 삭제 완료.")
                    return True
                else:
                    print(f"⚠️ 에이전트 (ID: {agent_id})를 찾을 수 없습니다.")
                    return False
                
        except Exception as e:
            print(f"❌ 에이전트 삭제 실패: {e}")
            if self.conn:
                self.conn.rollback()
            return False
        
    def get_user(self, user_id: str) -> Optional[dict]:
        """사용자 조회"""
        try:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(
                    "SELECT * FROM users WHERE user_id = %s",
                    (user_id,)
                )
                row = cur.fetchone()
                
                if row:
                    return {
                        'user_id': row['user_id'],
                        'user_name': row['user_name'],
                        'created_at': row['created_at'].strftime('%Y-%m-%d %H:%M:%S')
                    }
                return row
        except Exception as e:
            print(f"❌ 사용자 조회 실패: {e}")
            return None