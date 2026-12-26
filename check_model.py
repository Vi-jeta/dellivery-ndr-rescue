"""Run against a real llama-server on localhost. No customer records required."""
import os
import llm
from agent import turn
CASES=[
    ('en','Could the courier swing by again once I am home?', 'retry'),
    ('hinglish','Bhai ek aur baar parcel le aana', 'retry'),
    ('hi','कृपया पार्सल एक बार और लाएँ।', 'retry'),
    ('ta','பார்சலை இன்னொரு முறை கொண்டு வர முடியுமா?', 'retry'),
    ('en','Can I settle the bill by card?', 'pay'),
    ('hinglish','Kya card se paise de sakta hu?', 'pay'),
    ('hi','क्या कार्ड से पैसे दे सकता हूँ?', 'pay'),
    ('ta','கார்டு மூலம் பணம் செலுத்த முடியுமா?', 'pay'),
]
if __name__=='__main__':
    assert llm.ready(), 'Start llama-server first'
    os.environ['LOCAL_MODEL']='Qwen3-0.6B'
    passed=0
    for lang,text,expected in CASES:
        c=dict(status='open',language=lang,brand='Demo',cod_amount=500)
        reply=turn(c,text)
        print(lang,expected,c.get('inference'),reply,flush=True)
        assert c['status']!='queued'
        passed+=c.get('inference')=='Qwen · '+expected
    print(passed,'/',len(CASES))
