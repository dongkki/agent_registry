# cli_app.py

import os
import uuid
import json
from datetime import datetime
from dotenv import load_dotenv

# 모듈 임포트
from core_models import Agent, AgentConfig, AgentType, Message
from db_manager import DatabaseManager
from gemini_manager import GeminiManager

load_dotenv() # .env 파일 로드
    
# DB 환경 변수 로드
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", 5432)
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")

# 데이터베이스 연결
db = DatabaseManager(
    host=DB_HOST,
    port=DB_PORT,
    database=DB_NAME, # 실제 작업 DB 이름 사용
    user=DB_USER,
    password=DB_PASSWORD
)

# ============================================================
# CLI 인터페이스
# ============================================================
class AgentCLI:
    """명령줄 인터페이스"""
    
    def __init__(self, db_manager: DatabaseManager, gemini_manager: GeminiManager):
        self.db = db_manager
        self.gemini = gemini_manager
    
    def print_separator(self, char='=', length=60):
        print(char * length)
    
    def print_header(self, text: str):
        self.print_separator()
        print(text)
        self.print_separator()

    def display_agent_types(self):
        """에이전트 타입 표시"""
        self.print_header("AI Agent Registry System")
        print("📋 사용 가능한 에이전트 타입:")
        
        types = AgentType.get_all_types()
        for i, agent_type in enumerate(types, 1):
            print(f" {i}. {agent_type['display']} - {agent_type['description']}")
        
        print("-" * 60)
        self.print_separator()
    
    def create_agent_interactive(self, user_id: str):
        """에이전트 생성"""
        print("🤖 에이전트 생성")
        
        while True:
            choice = input("\n생성할 에이전트 타입 번호 (종료: q): ").strip()
            
            if choice.lower() == 'q':
                break
            
            try:
                index = int(choice) - 1
                agent_type_data = AgentType.get_type_by_index(index)
                
                if not agent_type_data:
                    print("❌ 잘못된 선택입니다.")
                    continue
                
                name = input(f"{agent_type_data['display']} 이름 입력: ").strip()
                if not name:
                    print("❌ 이름을 입력해주세요.")
                    continue
                
                # 에이전트 생성
                agent_id = str(uuid.uuid4())
                created_at = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                # AgentConfig는 **kwargs를 받으므로, 타입 데이터의 config 딕셔너리를 그대로 전달
                config = AgentConfig(**agent_type_data['config']) 
                
                agent = Agent(
                    id=agent_id,
                    name=name,
                    type=agent_type_data['key'],
                    type_display=agent_type_data['display'],
                    config=config,
                    created_at=created_at,
                    user_id=user_id
                )
                
                # DB에 저장
                if self.db.create_agent(agent):
                    print(f"✅ 에이전트 생성 완료: {name} ({agent_type_data['display']})")
                
            except ValueError:
                print("❌ 숫자를 입력해주세요.")
            except Exception as e:
                print(f"❌ 에러: {e}")
    
    def display_agents(self, user_id: str):
        """에이전트 목록 표시"""
        agents = self.db.get_user_agents(user_id)
        
        self.print_separator()
        print(f"사용자 {user_id}의 에이전트 목록:")
        self.print_separator()
        
        if not agents:
            print("생성된 에이전트가 없습니다.")
            return []
        
        for i, agent in enumerate(agents, 1):
            # config.__dict__ 대신 to_dict()를 사용하는 것이 좋지만, 
            # 기존 AgentConfig에 to_dict()를 추가했으므로 여기서는 dict로 변환
            config_dict = agent.config.__dict__ 
            
            print(f"\n{i}. 🤖 {agent.name}")
            print(f"타입: {agent.type_display}")
            print(f"ID: {agent.id}")
            print(f"생성일: {agent.created_at}")
            print(f"설정: {json.dumps(config_dict, indent=10, ensure_ascii=False)}")
        
        return agents
    
    def chat_with_agent(self, user_id: str):
        """에이전트와 채팅"""
        agents = self.display_agents(user_id)
        
        if not agents:
            return
        
        print("\n" + "=" * 60)
        choice = input("대화할 에이전트 번호 선택 (취소: q): ").strip()
        
        if choice.lower() == 'q':
            return
        
        try:
            index = int(choice) - 1
            if 0 <= index < len(agents):
                agent = agents[index]
                self.start_chat_session(agent, user_id)
            else:
                print("❌ 잘못된 선택입니다.")
        except ValueError:
            print("❌ 숫자를 입력해주세요.")
    
    def start_chat_session(self, agent: Agent, user_id: str):
        """채팅 세션 시작"""
        session_id = str(uuid.uuid4())
        
        # 기존 대화가 있으면 로드, 없으면 새로 생성
        # 여기서는 항상 새 세션을 생성하도록 유지합니다.
        self.db.create_chat_session(session_id, agent.id, user_id)
        
        self.print_separator()
        print(f"💬 {agent.name}와의 대화 (종료: /q)")
        print(f"모델 설정: Temp={agent.config.temperature}, MaxTokens={getattr(agent.config, 'max_tokens', 1000)}")
        self.print_separator()
        
        # DB에서 메시지를 로드하는 대신, 현재 세션의 메시지를 리스트로 관리 (간단한 CLI 구현)
        messages = [] 
        
        # 기존 세션을 로드하려면 여기서 messages = self.db.get_session_messages(session_id) 호출 필요
        
        while True:
            user_input = input("\n당신: ").strip()
            
            if user_input.lower() in ['/quit', '/exit', '/q']:
                print("대화를 종료합니다. (세션 ID:", session_id, ")")
                break
            
            if not user_input:
                continue
            
            # 1. 사용자 메시지 저장
            user_msg = Message(
                id=str(uuid.uuid4()),
                session_id=session_id,
                role='user',
                content=user_input,
                created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            )
            self.db.save_message(user_msg)
            messages.append(user_msg)
            
            # 2. AI 응답 생성
            print(f"\n{agent.name}: ", end='', flush=True)
            # GeminiManager의 chat 메서드는 전체 messages 리스트와 현재 user_input을 모두 받습니다.
            response = self.gemini.chat(agent, messages, user_input)
            
            # 응답 출력
            if response.startswith("❌"):
                print(response) # 오류 메시지 출력
                continue # 오류 발생 시 AI 응답 저장은 건너뜀
                
            print(response)
            
            # 3. AI 응답 저장
            ai_msg = Message(
                id=str(uuid.uuid4()),
                session_id=session_id,
                role='assistant',
                content=response,
                created_at=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            )
            self.db.save_message(ai_msg)
            messages.append(ai_msg)
    
    def delete_agent_interactive(self, user_id: str):
        """에이전트 목록을 표시하고, 사용자의 선택을 받아 에이전트를 삭제"""
        
        agents = self.display_agents(user_id)
        
        for i, agent in enumerate(agents, 1):
            print(f"{i} : {agent.name} / {agent.type}")
        
        if not agents:
            return
        
        self.print_separator("-")
        print("🗑️  에이전트 삭제")
        self.print_separator("-")
        
        choice = input("삭제할 에이전트 번호 선택 (취소: q): ").strip()
        
        if choice.lower() == 'q':
            return
        
        try:
            index = int(choice) - 1
            
            if 0 <= index < len(agents):
                agent = agents[index]
                agent_name = agent.name
                
                confirm = input(f"정말로 에이전트 '{agent_name}'을(를) 삭제하시겠습니까? (y/n): ").strip().lower()
                
                if confirm == 'y':
                    if self.db.delete_agent(agent.id):
                        print(f"✅ '{agent_name}' 에이전트가 성공적으로 삭제되었습니다.")
                    else:
                        print(f"❌ '{agent_name}' 에이전트 삭제에 실패했습니다.")
                else:
                    print("삭제를 취소했습니다.")
            else:
                print("❌ 잘못된 번호를 선택했습니다.")
            
        except ValueError:
            print("❌ 숫자를 입력해주세요.")
        except Exception as e:
            print(f"❌ 오류 발생: {e}")
    
    def regist_user(self):
        self.print_separator("-")
        user_id = input(f"생성 할 아이디를 입력하세요. : ").strip()
        user_name = input(f"사용자명을 입력하세요. : ").strip()
        self.print_separator("-")
        
        result = db.create_user(user_id, user_name)
        
        if result == True:
            self.print_separator("*")
            print(f"✅ {user_id} / {user_name} 사용자 생성에 성공하였습니다. 😊")
            self.print_separator("*")
            return True
        else:
            print("회원가입 실패ㅜㅜ")
            return False
            
    def login_user(self):
        self.print_separator("-")
        user_id = input(f"로그인 아이디를 입력하세요. (로그인 메뉴 가기 '/b'): ").strip()
        if user_id == '/b':
            return self.login_menu()
        self.print_separator("-")
        
        user = db.get_user(user_id)
        
        while True:
            if user:
                self.print_separator("*")
                print(f"✅ {user['user_name']}님 환영합니다. 😊")
                self.print_separator("*")
                return user
            else:
                self.print_separator("*")
                print("존재하지 않는 아이디입니다. 다시 시도해주세요.")
                user_id = input(f"로그인 아이디를 입력하세요. (로그인 메뉴 가기 '/b'): ").strip()
                if user_id == '/b':
                    return self.login_menu()
                self.print_separator("*")
                user = db.get_user(user_id)
    
    def login_menu(self):
        """로그인 메뉴"""
        while True:
            self.print_separator()
            print("📱 로그인 메뉴")
            print("1. 로그인")
            print("2. 회원가입")
            print("3. 종료")
            self.print_separator()
            
            choice = input("선택: ").strip()
            
            if choice == '1':
                user = self.login_user()
                return user['user_id'], user['user_name']
            elif choice == '2':
                self.regist_user()
            elif choice == '3':
                print("프로그램을 종료합니다.")
                exit(0)
            else:
                print("❌ 잘못된 선택입니다.")    
        
    def main_menu(self, user_id: str, user_name: str):
        """메인 메뉴"""
        while True:
            self.print_separator()
            print(f"{user_name}님 환영합니다. 😊")
            print("📱 메인 메뉴")
            print("1. 에이전트 생성")
            print("2. 에이전트 삭제")
            print("3. 에이전트 목록 보기")
            print("4. 에이전트와 대화하기")
            print("5. 종료")
            self.print_separator()
            
            choice = input("선택: ").strip()
            
            if choice == '1':
                self.display_agent_types()
                self.create_agent_interactive(user_id)
            elif choice == '2':
                self.delete_agent_interactive(user_id)
            elif choice == '3':
                self.display_agents(user_id)
            elif choice == '4':
                self.chat_with_agent(user_id)
            elif choice == '5':
                print("프로그램을 종료합니다.")
                break
            else:
                print("❌ 잘못된 선택입니다.")


# ============================================================
# 메인 함수
# ============================================================
def main():
    """메인 실행 함수"""
    print("🚀 AI Agent System 시작\n")
    
    if not db.connect():
        print("데이터베이스 연결에 실패했습니다. 설정을 확인하세요.")
        return
    
    # 테이블 초기화
    db.init_database()
    
    # 사용자 생성 (예시 사용자)
    #user_id = "user_12345"
    #db.create_user(user_id, "테스트사용자")
    
    # Gemini 매니저 초기화 (GEMINI_API_KEY 환경변수 사용)
    gemini = GeminiManager()
    
    # CLI 시작
    cli = AgentCLI(db, gemini)
    user_id, user_name = cli.login_menu()
    cli.main_menu(user_id, user_name)
    
    # 연결 종료
    db.disconnect()
    print("\n✅ 시스템 종료 완료")


if __name__ == "__main__":
    main()
