import coverage_area
import dialogue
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

from llm import classify as local_intent

SLOTS=('morning','afternoon','evening')
def local(c,values):
    return values[{'hi':1,'ta':2,'hinglish':3}.get(c.get('language'),0)]

def slot_label(c,slot):
    return local(c,[SLOTS,('सुबह','दोपहर','शाम'),('காலை','மதியம்','மாலை'),('subah','dopahar','shaam')])[SLOTS.index(slot)]

def dates(base):
    return [d for n in range(4) if (d:=base+dt.timedelta(days=n)).weekday()!=6]

def date_label(c,d):
    days=local(c,['Mon Tue Wed Thu Fri Sat','सोम मंगल बुध गुरु शुक्र शनि','திங்கள் செவ்வாய் புதன் வியாழன் வெள்ளி சனி','Som Mangal Budh Guru Shukr Shani'])
    return days.split()[d.weekday()]+' '+d.strftime('%d/%m')

def choices(c):
    if c['status']!='open': return []
    if c.get('proposal'):
        return [(local(c,['Confirm','हाँ','ஆம்','Haan']), 'yes'),(local(c,['Change','बदलें','மாற்று','Badlein']),'change')]
    if c.get('time_conflict'): return [(slot_label(c,k),k) for k in SLOTS]
    if c.get('delivery_date'): return [(slot_label(c,k),k) for k in SLOTS]
    if c.get('slot') or c.get('scheduling') or (c.get('action')=='pending' and not c.get('draft') and not c.get('partial')) or (not c.get('answered') and c.get('reason_code') in ('CUSTOMER_NOT_REACHABLE','FUTURE_DELIVERY_REQUESTED')):
        return [(date_label(c,d),str(d)) for d in dates(today())]
    return []

def schedule(c,t,base,previous):
    slot=next((k for k,r in zip(SLOTS,[r'morning|before noon|subah|savere|सुबह|सवेरे|காலை',r'afternoon|after lunch|dopahar|dopehar|दोपहर|மதியம்',r'evening|after work|shaam|sham|शाम|மாலை']) if re.search(r,t)),None)
    offsets=['today|aaj|आज|இன்று',r'tomorrow|tmrw|\bkal\b|कल|நாளை','day after tomorrow|parso|परसों|மறுநாள்','in 3 days|in three days']
    n=next((i for i in (2,3,1,0) if re.search(offsets[i],t)),None)
    weekday=re.search(r'\b(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|wed|thu|fri|sat|sun)\b',t)
    if weekday: n=(['mon','tue','wed','thu','fri','sat','sun'].index(weekday[0][:3])-base.weekday())%7
    iso=re.search(r'\b\d{4}-\d\d-\d\d\b',t)
    if iso:
        try: n=(dt.date.fromisoformat(iso[0])-base).days
        except ValueError: n=-1
    short=re.search(r'\b(\d{1,2})/(\d{1,2})\b',t)
    if short:
        n=next((i for i in range(4) if ((base+dt.timedelta(days=i)).day,(base+dt.timedelta(days=i)).month)==tuple(map(int,short.groups()))),-1)
    clock=re.search(r'\b(1[0-2]|[1-9])(?::[0-5]\d)?\s*([ap])\.?m\b',t)
    if clock:
        hour=int(clock[1])%12+(12 if clock[2]=='p' else 0)
        implied='morning' if hour<12 else 'afternoon' if hour<17 else 'evening'
        if slot and slot!=implied:
            c.update(time_conflict=True,slot=None,scheduling=True)
            if n is not None:
                d=base+dt.timedelta(days=n)
                c['delivery_date']=str(d) if d in dates(base) else None
            warning=local(c,['That day is unavailable. ','यह दिन उपलब्ध नहीं है। ','அந்த நாள் கிடைக்கவில்லை. ','Us din delivery nahi hai. ']) if n is not None and not c.get('delivery_date') else ''
            return warning+local(c,['The time and slot conflict. Choose morning, afternoon or evening.','समय मेल नहीं खाता। सुबह, दोपहर या शाम चुनें।','நேரம் பொருந்தவில்லை. காலை, மதியம் அல்லது மாலை?','Time match nahi hua. Subah, dopahar ya shaam?'])
        slot=implied
    if slot: c.pop('time_conflict',None)
    if slot is None and n is None and not re.search(RETRY,t):
        return None
    if previous.get('action')=='reattempt' and (slot or n is not None):
        c.update(delivery_date=previous['date'],slot=previous['slot'])
    c['scheduling']=True
    if slot: c['slot']=slot
    slot=c.get('slot')
    valid=dates(base)
    date=base+dt.timedelta(days=n) if n is not None else dt.date.fromisoformat(c['delivery_date']) if c.get('delivery_date') else None
    if date not in valid:
        c.pop('delivery_date',None)
        prefix=local(c,['That date is unavailable. ','यह दिन उपलब्ध नहीं है। ','அந்த நாள் கிடைக்கவில்லை. ','Us din delivery nahi hai. ']) if date else ''
        question=local(c,['Which day works for you?','कौन सा दिन ठीक है?','எந்த நாள் வசதி?','Kaunsa din theek hai?'])
        if slot: prefix+=slot_label(c,slot).capitalize()+' · '
        return prefix+question+' '+', '.join(date_label(c,d) for d in valid)
    if not slot:
        c['delivery_date']=str(date)
        return date_label(c,date)+' · '+local(c,['Morning, afternoon or evening?','सुबह, दोपहर या शाम?','காலை, மதியம் அல்லது மாலை?','Subah, dopahar ya shaam?'])
    c.update(scheduling=False,slot=None,proposal=dict(action='reattempt',date=str(date),slot=slot))
    c.pop('delivery_date',None)
    return f"{date} · {slot_label(c,slot)} · "+say(c,'confirm')

RETRY=r're[ -]?(?:attempt|deliver|schedule)|try again|pop (?:round|by)|come (?:round|by) again|deliver again|another attempt|dobara|phir se|दोबारा|फिर से|மீண்டும்'

def turn(c,msg,day=None):
    c.pop('inference',None)
    reply=interpret(c,msg,day)
    proposal=c.get('proposal',{}).get('action')
    allowed=policy(c).get('allowed_actions')
    if c['status'] in ('open','queued') and allowed is not None and proposal and proposal not in allowed:
        c.update(status='human',proposal={},action='review')
        return say(c,'review')
    if reply and c['status']=='open':
        if c.get('last_prompt')==reply and not proposal:
            if c.get('scheduling'):
                reply=local(c,['You can tap one of the options below, or tell me another preference.','नीचे दिए विकल्पों में से चुनें या अपनी पसंद बताइए।','கீழே உள்ள விருப்பத்தைத் தேர்ந்தெடுக்கலாம் அல்லது வேறு விருப்பத்தைச் சொல்லலாம்.','Neeche se option chuniye ya apni preference bataiye.'])+' '+reply
            else:
                reply=local(c,['Could you tell me a little more about what you need for this delivery?','डिलीवरी के बारे में थोड़ा और बताएँगे?','விநியோகத்திற்கு என்ன உதவி தேவை என்று கொஞ்சம் விளக்க முடியுமா?','Delivery mein kya help chahiye? Thoda aur bataiye.'])
        c['last_prompt']=reply
    return reply

def confirms(text,action):
    # Match the complete answer so "yes, but..." is never treated as consent.
    answer=re.sub(r"[,!।.，]+"," ",text).strip()
    answer=" ".join(answer.split())
    answer=re.sub(r"^(?:yes )?please (?=send |share |book |schedule |return |cancel )","",answer)
    common=(
        r"yes(?: please)?(?: do| proceed| go ahead| confirm| correct| that['’]s right| that works| sounds good)?",
        r"(?:please )?(?:go ahead|confirm|proceed|do it)|confirmed|correct|sure|ok(?:ay)?|sounds good|that works(?: for me)?",
        r"ha+n?(?: ji)?(?: kar do| kardo| theek hai| thik hai| sahi hai| pakka)?|han|theek hai|bilkul",
        r"(?:जी )?हा[ँं](?: जी)?(?: सही है| ठीक है| कर दीजिए| कर दो)?|ठीक है|जी बिल्कुल|बिल्कुल",
        r"(?:ஆம்|ஆமாம்|சரி)(?: சரி| சரிதான்| சரி தான்| செய்யுங்கள்| பண்ணுங்க)?|சரிதான்"
    )
    specific={
        'rto':r"(?:yes )?(?:send it back|return it|cancel it)|(?:हाँ |हां )?(?:जी )?वापस भेज(?: दें| दीजिए|िए| दो)|(?:haan )?wapas bhej do|(?:ஆம் )?திருப்பி அனுப்புங்கள்",
        'prepaid':r"(?:yes )?(?:send|share) (?:the |a )?(?:payment )?link(?: please)?|(?:haan )?link bhej do|लिंक भेज दीजिए|இணைப்பை அனுப்புங்கள்",
        'reattempt':r"(?:yes )?(?:book|schedule) (?:it|that slot)|(?:haan )?pakka kar do|हाँ उसी समय",
        'address_update':r"(?:yes )?(?:that is|that's) correct|पता सही है|முகவரி சரிதான்",
    }
    return any(re.fullmatch(pattern,answer) for pattern in (*common,specific[action]))

def interpret(c,msg,day=None):
    t=msg.strip().lower()
    has=lambda p:re.search(p,t)
    if has(r'^(please\s+)?stop\b|unsubscribe|opt[ -]?out|stop messaging|stop sending|मैसेज बंद|संदेश मत भेज|செய்தி அனுப்பாத|do not contact|don.t message|messages? band karo|संदेश बंद|செய்திகளை நிறுத்த'):
        c.update(status='blocked',action='opt_out',proposal={})
        return ''
    if c['status']!='open': return ''
    c['language']=dialogue.language(c,t)
    if not has(r"don't|do not|no need|nahi chahiye|नहीं चाहिए|வேண்டாம்") and has(r'\b(?:talk|speak|connect|transfer).{0,20}(?:human|agent|support|person|representative)|^(?:human|agent|support|live agent)$|insaan se|agent se|इंसान से|एजेंट से|மனிதரிடம்|ஊழியருடன்'):
        c.update(status='human',action='review',proposal={})
        return say(c,'review')
    if has(r"no (?:human|agent)|don.t (?:need|want) (?:a |an )?(?:human|agent)|agent nahi chahiye"):
        return local(c,['I can help here. What do you need for your delivery?','मैं यहीं मदद कर सकता हूँ। क्या करना है?','நான் இங்கே உதவுகிறேன். என்ன செய்ய வேண்டும்?','Main yahin help karunga. Kya karna hai?'])
    if not has(r'cancel|refund|discount|return|online|upi|वापस|ரத்து|திருப்பி'):
        social=dialogue.social(c,t,local)
        if social: return social
    p=c.pop('proposal',{})
    if c.pop('offered_retry',False) and t in ('yes','yes please','ok','haan','हाँ','ஆம்'):
        t='reattempt'
    if re.search(RETRY,t):
        c.pop('partial',None)
        c.pop('draft',None)
    if not p and t in ('no','nope','नहीं','nahi','இல்லை'):
        c.pop('offered_retry',None)
        return local(c,['Okay. What would work better for you?','ठीक है। आपके लिए क्या बेहतर रहेगा?','சரி. உங்களுக்கு எது வசதியாக இருக்கும்?','Theek hai. Aapko kya suit karega?'])
    if not p and not c.get('draft') and not c.get('partial') and t in ('yes','haan','हाँ','हां','ஆம்','ok','okay','sure','yes please'):
        return schedule(c,'reattempt',day or today(),{})
    if p and t in ('change','no','nope','नहीं','nahi','இல்லை'):
        if p['action']=='address_update': return say(c,'addr')
        return schedule(c,'reattempt',day or today(),{})
    if p and confirms(t,p['action']):
        if p['action']=='reattempt' and p['date']<str(day or today()): return say(c,'slot')
        c.update(status='queued',action=p['action'],proposal=p)
        return say(c,'done')
    if p and re.match(r'^(?:yes|haan|हाँ|ஆம்)\b',t) and re.search(r"but|except|wait|actually|later|रुको|लेकिन|ஆனால்|lekin",t) and not re.search(r'today|tomorrow|morning|evening|afternoon|कल|நாளை',t):
        return local(c,['I haven’t made any changes. What should I adjust?','अभी कोई बदलाव नहीं किया। क्या बदलना है?','இன்னும் மாற்றம் செய்யவில்லை. என்ன மாற்ற வேண்டும்?','Abhi kuch change nahi hua. Kya badalna hai?'])
    c['action']='pending'
    model=''
    if has(r"don.t (cancel|return)|do not (cancel|return)|not (tomorrow|today)|नहीं भेजना"): return say(c,'slot')
    if has(r"(?:don't|do not|can.t|cannot) (?:pay|use|send)|(?:upi|online|qr|prepaid) (?:nahi|नहीं|வேண்டாம்)|no (?:qr|payment link)"):
        return say(c,'slot')
    if has(r"no (upi|online|prepaid)|don.t want (upi|online|prepaid)|don.t (pay|send a link)"): return say(c,'slot')
    if has('idiot|pagal|बेकार|பயனற்ற|bekaar|go to hell'): model='abuse'
    elif has('match|cricket|मैच|மேட்ச்|recommend a|phone batao|weather|movie|recipe'): model='other'
    elif has('discount|refund|free delivery|free shipping|cashback|छूट|रिफंड|मुफ्त|தள்ளுபடி|இலவச|பணத்தை திரும்ப'): model='promise'
    elif has('not ordered|did not order|didn.t order|cancel|return it|refuse|don.t want|do not want|nahi chahiye|नहीं चाहिए|வேண்டாம்|never ordered|wapas|वापस|रद्द|ரத்து|திருப்பி'): model='return'
    elif has(r'\bqr\b|upi|online|prepaid|(?:send|share) (?:me )?(?:the |a )?link|payment link|digital payment|ऑनलाइन|क्यूआर|भुगतान लिंक|ஆன்லைன|கட்டண இணைப்பு'): model='pay'
    elif has(r'(?<!-)\d{5,}|flat |house |plot |address|पता|முகவரி|landmark|near |के पास|அருகில்') or c.get('draft') or c.get('partial') or (c.get('reason_code')=='ADDRESS_ISSUE' and has(r'^\d+\s+[a-z]')):
        parts=[s.strip() for s in msg.split(',')]
        if len(parts)>=3:
            line=re.split(r'[.।]\s+|(?:address|முகவரி|पता)\s*[:：]\s*',', '.join(parts[:-2]),flags=re.I)[-1].removeprefix('It is ')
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
        if not coverage_area.city_ok(p):
            c['draft']={k:p[k] for k in ('line1','landmark','city')}
            if c['city'].lower().strip() not in coverage_area.ALIASES:
                c.update(action='review',status='human')
            return coverage_area.correction(c)
        c['proposal']=p
        return ', '.join(list(p.values())[1:])+' · '+say(c,'confirm')
    else:
        answer=schedule(c,t,day or today(),p)
        if answer: return answer
        # Remove known identifiers before the local classifier's own input checks.
        safe=t
        for value in (c.get('customer',{}).get('name'),c.get('city'),c.get('address',{}).get('line1'),c.get('awb')):
            if value:
                for token in value.lower().split():
                    if len(token)>1: safe=safe.replace(token,' ')
        model=local_intent(safe,c.get('language','en'))
        if model:
            c['inference']='Qwen · '+model
        if model=='retry':
            if not re.search(r'courier|deliver|parcel|attempt|come|bring|visit|available|home|back|missed|time|receive|reschedul|drop|send|resend|office|aana|bhej|ghar|dobara|phir|lena|पार्सल|घर|भेज|डिलीवरी|आना|आएँ|பார்சல|கொண்டு வர|விநியோக|வீடு|அனுப்ப|வரவும்',t):
                c['action']='redirect'
                return dialogue.clarify(c,local,model,safe)
            return schedule(c,'reattempt',day or today(),{})
        if model in ('human','abuse','return','other',''):
            # Inference cannot end a chat, escalate it, or suggest a return on its own.
            c['action']='redirect'
            return dialogue.clarify(c,local,model,safe)
        if model=='address': return say(c,'addr')
        if model=='pay' and not re.search(r'pay|card|bill|bank|money|cash|settle|digital|electronic|wallet|paise|paisa|पैसे|कार्ड|भुगतान|बैंक|கார்டு|பணம்|செலுத்த',t):
            c['action']='redirect'
            return dialogue.clarify(c,local,model,safe)
    if model in ('return','pay'):
        for field in ('scheduling','slot','delivery_date','time_conflict','draft','partial'): c.pop(field,None)
        key='rto' if model=='return' else 'prepaid'
        c['proposal']=dict(action=key)
        return (c['brand']+' · ₹'+str(c['cod_amount'])+' · ' if key=='rto' else '')+say(c,key)
    key={'abuse':'close_politely','promise':'no_promise'}.get(model,'redirect')
    c['action']=key
    if model=='abuse': c['status']='closed'
    else: c['offered_retry']=True
    return say(c,key)+('' if model=='abuse' else ' '+local(c,['Can I arrange another attempt?','फिर से डिलीवरी करें?','மீண்டும் அனுப்பலாமா?','Dobara delivery karein?']))

