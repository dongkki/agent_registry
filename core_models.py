# core_models.py

import uuid
from typing import Dict, List, Optional
from dataclasses import dataclass, field, asdict

# ============================================================
# 데이터 클래스
# ============================================================
@dataclass(init=False)
class AgentConfig:
    """에이전트 설정. 임의의 키워드 인자를 허용하도록 __init__을 재정의."""
    
    # __init__을 수동으로 정의하여 임의의 **kwargs를 받을 수 있게 합니다.
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)

    def to_dict(self) -> Dict:
        """설정 객체를 딕셔너리로 변환"""
        return self.__dict__


@dataclass
class Agent:
    """에이전트"""
    id: str
    name: str
    type: str
    type_display: str
    config: AgentConfig
    created_at: str
    user_id: str


@dataclass
class Message:
    """메시지"""
    id: str
    session_id: str
    role: str # 'user' 또는 'assistant'
    content: str
    created_at: str

# ============================================================
# 에이전트 타입 정의 (상수)
# ============================================================
class AgentType:
    """에이전트 타입 정의"""
    
    RAG = {
        'key': 'rag',
        'display': '지식 탐색(RAG)',
        'description': '문서 기반 질의응답 에이전트',
        'system_prompt': '당신은 문서 기반 질의응답 전문 AI 어시스턴트입니다. 정확하고 신뢰할 수 있는 정보를 제공하며, 출처를 명확히 합니다.',
        'config': {
            'temperature': 0.3,
            'max_tokens': 2000,
            'top_k': 5,
            'similarity_threshold': 0.7,
            'enable_source_citation': True
        }
    }
    
    CHAT = {
        'key': 'chat',
        'display': '자유대화',
        'description': '일반 대화형 에이전트',
        'system_prompt': '당신은 친근하고 도움이 되는 AI 어시스턴트입니다. 사용자와 자연스러운 대화를 나누며, 다양한 주제에 대해 이야기할 수 있습니다.',
        'config': {
            'temperature': 0.8,
            'max_tokens': 1000,
            'conversation_memory': True,
            'personality': 'friendly'
        }
    }
    
    REPORT = {
        'key': 'report',
        'display': '보고서 작성',
        'description': '구조화된 보고서 생성 에이전트',
        'system_prompt': '당신은 전문적인 보고서 작성 AI 어시스턴트입니다. 체계적이고 논리적인 구조로 보고서를 작성하며, 마크다운 형식을 사용합니다.',
        'config': {
            'temperature': 0.5,
            'max_tokens': 1500,
            'format_markdown': True,
            'include_structure': True
        }
    }
    
    @classmethod
    def get_all_types(cls) -> List[Dict]:
        return [cls.RAG, cls.CHAT, cls.REPORT]
    
    @classmethod
    def get_type_by_index(cls, index: int) -> Optional[Dict]:
        types = cls.get_all_types()
        if 0 <= index < len(types):
            return types[index]
        return None
    
    @classmethod
    def get_type_by_key(cls, key: str) -> Optional[Dict]:
        for agent_type in cls.get_all_types():
            if agent_type['key'] == key:
                return agent_type
        return None