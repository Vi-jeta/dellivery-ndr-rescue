import re, datetime as dt, os, httpx, json

def today():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=5.5))).date()

# Templates are indexed by locale. Only validated proposals can leave this module.
from pathlib import Path
brands=json.loads(Path(__file__).with_name('brands.json').read_text(encoding='utf-8-sig'))
def policy(c):
    return brands.get(c.get('brand'),{})

def say(c,key):
    rows={
    'success_reattempt':'Delivery scheduled. Thank you!|डिलीवरी तय हो गई। धन्यवाद!|விநியோகம் திட்டமிடப்பட்டது. நன்றி!|Delivery schedule ho gayi. Dhanyavaad!',
    'success_rto':'Return confirmed. Thank you for letting us know.|वापसी दर्ज हुई। धन्यवाद।|திருப்பி அனுப்புவது உறுதி செய்யப்பட்டது. நன்றி.|Return confirm ho gaya. Dhanyavaad.',
    'success_prepaid':'Payment link requested from the carrier.|भुगतान लिंक का अनुरोध भेजा गया।|கட்டண இணைப்பு கோரப்பட்டது.|Payment link request bhej di.',
    'success_address_update':'Address updated.|पता बदल गया।|முகவரி புதுப்பிக்கப்பட்டது.|Address update ho gaya.',
    'review':'The desk needs to check this request.|टीम अनुरोध जाँचेगी।|குழு கோரிக்கையை சரிபார்க்கும்.|Team check karegi.',
    'slot':'Which day and time works? Today through three days ahead, except Sundays. Morning, afternoon or evening.|किस दिन और समय आएँ? आज से तीन दिन तक, रविवार छोड़कर। सुबह, दोपहर या शाम।|எந்த நாள், நேரம்? இன்று முதல் மூன்று நாட்களுக்குள், ஞாயிறு தவிர. காலை, மதியம் அல்லது மாலை.|Kab aayein? Aaj se 3 din tak, Sunday chhodkar. Subah, dopahar ya shaam?',
    'addr':'Send house number and street, landmark, six-digit PIN (comma separated).|घर नंबर और सड़क, लैंडमार्क, छह अंक का पिन भेजें।|வீட்டு எண் மற்றும் தெரு, அருகிலுள்ள இடம், ஆறு இலக்க பின் அனுப்பவும்.|House number aur street, landmark, 6 digit PIN bhejein.',
    'pin':'Please check the six-digit serviceable PIN.|कृपया सेवा क्षेत्र का छह अंक का पिन जाँचें।|சேவைக்குரிய ஆறு இலக்க பின் சரிபார்க்கவும்.|6 digit serviceable PIN check karein.',
    'prepaid':'Switch COD to a payment link?|ऑनलाइन भुगतान लिंक चाहिए?|ஆன்லைன் கட்டண இணைப்பு வேண்டுமா?|Online payment link chahiye?',
    'rto':'Please check with your household. Confirm return to sender?|परिवार से पूछ लें। पार्सल वापस भेजें?|வீட்டில் கேட்டு உறுதி செய்யவும். திருப்பி அனுப்பவா?|Ghar mein pooch lein. Parcel wapas bhejein?',
    'confirm':'Confirm?|पुष्टि करें?|உறுதி செய்கிறீர்களா?|Sahi hai?',
    'done':'Request received for processing.|अनुरोध मिला।|கோரிக்கை பெறப்பட்டது.|Request mil gayi.',
    'close_politely':'Sorry for the inconvenience. We’ll close this chat.|असुविधा के लिए खेद है। बातचीत समाप्त करते हैं।|சிரமத்திற்கு வருந்துகிறோம். உரையாடலை முடிக்கிறோம்.|Maaf kijiye. Chat band kar rahe hain.',
    'no_promise':'I can’t promise discounts, refunds or free delivery.|छूट, रिफंड या मुफ्त डिलीवरी का वादा नहीं कर सकते।|தள்ளுபடி, பணத்திருப்பு அல்லது இலவச விநியோகம் உறுதியளிக்க முடியாது.|Discount, refund ya free delivery ka promise nahi kar sakte.',
    'redirect':'I can only help with this delivery.|मैं केवल डिलीवरी में मदद कर सकता हूँ।|இந்த விநியோகத்திற்கு மட்டும் உதவ முடியும்.|Sirf delivery mein madad kar sakte hain.',
    'start':'Delivery failed|डिलीवरी नहीं हो सकी|விநியோகம் தோல்வி|Delivery nahi hui'}
    lang=c.get('language','en')
    allowed=policy(c).get('languages')
    if allowed and lang not in allowed: lang=allowed[0]
    return rows[key].split('|')[{'hi':1,'ta':2,'hinglish':3}.get(lang,0)]

def opening(c):
    prompt={'ADDRESS_ISSUE':'addr','COD_NOT_READY':'prepaid','CUSTOMER_REFUSED':'rto'}.get(c['reason_code'],'slot')
    action={'addr':'address_update','slot':'reattempt'}.get(prompt,prompt)
    if action not in policy(c).get('allowed_actions',[action]): prompt='redirect'
    return policy(c).get('greeting',{}).get(c['language'],'')+f"{say(c,'start')} · {c['brand']} · ₹{c['cod_amount']} · {c['items'][0]['name']}\n"+say(c,prompt)

def local_intent(t):
    if not os.getenv('LOCAL_MODEL'): return ''
    # Send only a closed vocabulary of intent cues. Drop all free text.
    allowed=set("want pay cash link payment online money digital card accept refuse send back reject parcel order bad service discount cost offer free refund no not never delivery later ghar paisa paise nahi nahiin lena lautao bhejo".split())
    t=' '.join(w for w in t.split() if w in allowed)
    if not t: return ''
    options=['return','pay','other','abuse','promise']
    try:
        r=httpx.post('http://127.0.0.1:11434/api/generate',json=dict(model=os.environ['LOCAL_MODEL'],stream=False,format={'type':'object','properties':{'intent':{'type':'string','enum':options}},'required':['intent']},prompt='Classify delivery reply only. pay means request online link. return means refusal. promise means discount or refund request.\n'+t),timeout=6)
        return json.loads(r.json()['response'])['intent']
    except Exception: return ''

def turn(c,msg,day=None):
    reply=interpret(c,msg,day)
    proposal=c.get('proposal',{}).get('action')
    allowed=policy(c).get('allowed_actions')
    if c['status'] in ('open','queued') and allowed is not None and proposal and proposal not in allowed:
        c.update(status='human',proposal={},action='review')
        return say(c,'review')
    return reply

def interpret(c,msg,day=None):
    t=msg.strip().lower()
    has=lambda p:re.search(p,t)
    if has(r'^(please\s+)?stop\b|unsubscribe|stop messaging|do not contact|don.t message|messages? band karo|संदेश बंद|செய்திகளை நிறுத்த'):
        c.update(status='blocked',action='opt_out',proposal={})
        return ''
    if c['status']!='open': return ''
    if has('[ऀ-ॿ]'): c['language']='hi'
    elif has('[஀-௿]'): c['language']='ta'
    elif has(r'\b(haan|nahi|kal|parso|aaj|ghar|karo|bhej|galat|chahiye|hai|kya|tha)\b'): c['language']='hinglish'
    elif has(r'\b(please|tomorrow|address is|return|want|online instead)\b'): c['language']='en'
    p=c.pop('proposal',{})
    if p.get('action')=='reattempt' and re.fullmatch(r'(morning|afternoon|evening|subah|shaam|सुबह|शाम|காலை|மாலை)( please)?',t):
        c['offset']=(dt.date.fromisoformat(p['date'])-(day or today())).days
    if p and re.fullmatch(r'(yes(,? (correct|please|confirm|that.s right))?|sure|correct|confirmed|confirm|okay|ok|han|ha|जी हाँ|हां|சரி|ஆம் சரி|haan( sahi hai)?|हाँ(,? सही है)?|ஆம்(,? சரி)?)[.!।]*',t):
        if p['action']=='reattempt' and p['date']<str(day or today()): return say(c,'slot')
        c.update(status='queued',action=p['action'],proposal=p)
        return say(c,'done')
    c['action']='pending'
    model=''
    if has(r"don.t (cancel|return)|do not (cancel|return)|not (tomorrow|today)|नहीं भेजना"): return say(c,'slot')
    if has(r"no (upi|online|prepaid)|don.t want (upi|online|prepaid)|don.t (pay|send a link)"): return say(c,'slot')
    if has('idiot|pagal|बेकार|பயனற்ற|bekaar|go to hell'): model='abuse'
    elif has('match|cricket|मैच|மேட்ச்'): model='other'
    elif has('discount|refund|free delivery|छूट|தள்ளுபடி'): model='promise'
    elif has('not ordered|did not order|didn.t order|cancel|return it|refuse|don.t want|do not want|nahi chahiye|नहीं चाहिए|வேண்டாம்|never ordered|wapas|वापस|रद्द|ரத்து|திருப்பி'): model='return'
    elif has('upi|online|prepaid|ऑनलाइन|ஆன்லைன'): model='pay'
    elif has(r'(?<!-)\d{5,}|flat |house |plot |address|पता|முகவரி|landmark|near |के पास|அருகில்') or c.get('draft') or c.get('partial') or (c.get('reason_code')=='ADDRESS_ISSUE' and has(r'^\d+\s+[a-z]')):
        parts=[s.strip() for s in msg.split(',')]
        if len(parts)>=3:
            line=re.split(r'[.।]\s+|address:\s*',', '.join(parts[:-2]),flags=re.I)[-1].removeprefix('It is ')
            mark=re.sub(r'^(near|landmark)\s+|\s+(ke paas|के पास|அருகில்)$','',parts[-2],flags=re.I)
            if re.search(r'\d',line) and len(line)>4 and len(mark)>1:
                c['draft']=dict(line1=line,landmark=mark,city=c['city'])
        if not c.get('draft'):
            fields=c.setdefault('partial',{})
            pin=has(r'(?<!\d)[1-9]\d{5}(?!\d)')
            if pin: fields['pincode']=pin[0]
            clean=re.sub(r'(?i)(?:pin(?:code)?\s*:?\s*)?\b\d{5,6}\b','',msg).strip(' ,.')
            chunks=re.split(r'(?i)\b(?:near|landmark)\b\s*:?\s*',clean,maxsplit=1)
            if re.search(r'\d',chunks[0]) and len(chunks[0])>=4:
                fields['line1']=chunks[0].strip(' ,')
            if len(chunks)>1 and len(chunks[1])>1:
                fields['landmark']=chunks[1].strip(' ,')
            if not all(fields.get(k) for k in ('line1','landmark')): return say(c,'addr')
            c['draft']=dict(line1=fields['line1'],landmark=fields['landmark'],city=c['city'])
            if fields.get('pincode'): t=fields['pincode']
        c.pop('partial',None)
        pin=has(r'(?<!\d)[1-9]\d{5}(?!\d)')
        if not pin: return say(c,'pin')
        p=dict(action='address_update',**c.pop('draft'),pincode=pin[0])
        c['proposal']=p
        return ', '.join(list(p.values())[1:])+' · '+say(c,'confirm')
    else:
        offset=next((n for n,r in enumerate(['today|aaj|आज|இன்று','tomorrow|kal|कल|நாளை','day after tomorrow|parso|परसों|நாளை மறுநாள்|நாளைமறுநாள்|மறுநாள்','in 3 days|in three days']) if has(r)),c.get('offset'))
        if has('day after tomorrow|மறுநாள்'): offset=2
        slot=next((k for k,r in [('morning','morning|subah|सुबह|காலை'),('afternoon','afternoon|dopahar|dopehar|दोपहर|மதியம்'),('evening','evening|shaam|sham|शाम|மாலை')] if has(r)),c.get('slot'))
        weekday=has(r'\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b')
        if weekday:
            target=['monday','tuesday','wednesday','thursday','friday','saturday','sunday'].index(weekday[0])
            offset=(target-(day or today()).weekday())%7
        iso=has(r'\b\d{4}-\d\d-\d\d\b')
        if iso:
            try: offset=(dt.date.fromisoformat(iso[0])-(day or today())).days
            except ValueError: return say(c,'slot')
        if offset is not None or slot:
            c.update(offset=offset,slot=slot)
            if offset is None or not slot: return say(c,'slot')
            c.update(offset=None,slot=None)
            if not 0<=offset<=3: return say(c,'slot')
            date=(day or today())+dt.timedelta(days=offset)
            if date.weekday()==6: return say(c,'slot')
            c['proposal']=dict(action='reattempt',date=str(date),slot=slot)
            label={'hi':['सुबह','दोपहर','शाम'],'ta':['காலை','மதியம்','மாலை'],'hinglish':['subah','dopahar','shaam']}.get(c.get('language'),['morning','afternoon','evening'])[['morning','afternoon','evening'].index(slot)]
            return f"{date} · {label} · "+say(c,'confirm')
        model=local_intent(t)
    if model in ('return','pay'):
        key='rto' if model=='return' else 'prepaid'
        c['proposal']=dict(action=key)
        return (c['brand']+' · ₹'+str(c['cod_amount'])+' · ' if key=='rto' else '')+say(c,key)
    key={'abuse':'close_politely','promise':'no_promise'}.get(model,'redirect')
    c['action']=key
    if model=='abuse': c['status']='closed'
    return say(c,key)+('' if model=='abuse' else ' '+say(c,'slot'))
