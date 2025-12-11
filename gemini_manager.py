# gemini_manager.py

import os
from typing import List
import google.generativeai as genai
from core_models import Agent, AgentType, Message

# ============================================================
# Gemini AI 매니저
# ============================================================
class GeminiManager:
    """Google Gemini AI 관리"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        if self.api_key:
            genai.configure(api_key=self.api_key)
            print("✅ Gemini API 설정 완료")
        else:
            print("⚠️  Gemini API 키가 설정되지 않았습니다. GEMINI_API_KEY 환경변수를 설정하세요.")
    
    def _convert_messages_to_gemini_history(self, messages: List[Message]) -> List[dict]:
        """DB Message 객체 리스트를 Gemini Chat History 포맷으로 변환"""
        
        history = []
        for msg in messages:
            # 1. 역할 변환: 'assistant' -> 'model'
            role = 'model' if msg.role == 'assistant' else msg.role
            
            # 2. Gemini Chat History 포맷으로 변환
            history.append({
                # Gemini Chat History는 'user'와 'model' 역할만 허용
                'role': role,
                'parts': [{"text": msg.content}]
            })
        return history

    def chat(self, agent: Agent, messages: List[Message], user_input: str) -> str:
        """에이전트와 대화"""
        if not self.api_key:
            return "❌ Gemini API 키가 없어 응답을 생성할 수 없습니다."
            
        try:
            # 에이전트 타입 정보 가져오기
            agent_type = AgentType.get_type_by_key(agent.type)
            system_prompt = agent_type['system_prompt'] if agent_type else ""
            
            # 모델 설정
            generation_config = {
                'temperature': agent.config.temperature,
                'max_output_tokens': getattr(agent.config, 'max_tokens', 1000), 
            }
            
            model = genai.GenerativeModel(
                model_name='gemini-2.5-flash', # 기본 모델 지정
                generation_config=generation_config,
                system_instruction=system_prompt
            )
            
            # 대화 히스토리 구성 및 변환
            history = self._convert_messages_to_gemini_history(messages)
            
            # 채팅 세션 시작
            # (주의: History에 system 역할이 포함되지 않았는지 확인. 이미 AgentType에서 분리함)
            chat = model.start_chat(history=history)
            
            # 응답 생성
            response = chat.send_message(user_input)
            
            # Safety filter 등 문제 발생 시 오류 메시지 반환
            if not response.candidates:
                return f"❌ 응답 생성 실패: Safety Filtering 또는 기타 문제로 응답이 생성되지 않았습니다."
                
            return response.text
            
        except Exception as e:
            return f"❌ 응답 생성 실패: {e}"