"""Conversation repair and small talk. These responses cannot authorize a write."""
import re

def language(c,t):
    if re.search('[஀-௿]',t): return 'ta'
    if re.search('[ऀ-ॿ]',t): return 'hi'
    if re.fullmatch(r'(?:hi+|hey+|hello+|good morning|good evening)[!?. ]*',t) and not c.get('hellos'): return 'en'
    if re.search(r'\b(arre|namaste|namaskar|bhai|ji|kaise|ho|haan|nahi|kal|parso|aaj|ghar|karo|bhej|galat|chahiye|hai|kya|tha|aap|mujhe|mera|kab|kahan|batao|karo|yaar|shukriya|subah|shaam|sahi|madad|koi|bolo|suno|paise|karna|sakta|aana|hoga|raha|kyun)\b',t): return 'hinglish'
    if re.search(r'\b(tomorrow|where|what|which|who|why|could|can you|my|i|please|how|want|thanks|good morning|good evening)\b',t): return 'en'
    return c.get('language') or 'en'

def social(c,t,loc):
    text=re.sub(r'[^\w\u0900-\u097f\u0b80-\u0bff]+',' ',t).strip()
    def tr(*a): return loc(c,a)
    greet=re.fullmatch(r'(?:(?:hi+|hey+|he+l+o+|hlo|haii+|hola|namaste|namaskar|vanakkam|हैलो|हेलो|नमस्कार|नमस्ते|हाय|வணக்கம்|ஹலோ|ஹாய்|good (?:morning|afternoon|evening)|ji|there|bhai|yaar|anyone there|are you there|koi hai|सुनिए|யாராவது இருக்கீங்களா|how are you|kaise ho|कैसे हो|நலமா) *)+',text)
    if greet or t in ('👋','🙏'):
        n=c.get('hellos',0)
        c['hellos']=n+1
        intro=tr('Hi! I can help with your missed delivery.','नमस्ते! आपकी डिलीवरी नहीं हो पाई थी। मैं मदद कर सकता हूँ।','வணக்கம்! உங்கள் பார்சலை வழங்க முடியவில்லை. நான் உதவுகிறேன்.','Namaste! Aapki delivery miss ho gayi thi. Main madad kar sakta hoon.') if n==0 else tr('I’m here!','जी, मैं यहीं हूँ।','நான் இங்கேதான் இருக்கிறேன்!','Haan ji, main yahin hoon!') if n%2 else tr('Hi again!','जी, बताइए।','வணக்கம், சொல்லுங்கள்!','Ji, boliye!')
    elif re.fullmatch(r'(?:ok |okay )?(?:thanks|thank you|thanks a lot|thank you so much|shukriya|dhanyavaad|धन्यवाद|शुक्रिया|நன்றி)',text):
        intro=tr('You’re welcome!','आपका स्वागत है!','மகிழ்ச்சி!','Koi baat nahi!')
    elif re.fullmatch(r'(?:i am |i m |im )?(?:confused|lost|a bit confused|not sure)|समझ नहीं आया|मुझे कुछ समझ नहीं आ रहा|எனக்கு ஒன்றும் புரியவில்லை|samajh nahi aa raha',text):
        return tr('No worries. Would you like your parcel delivered again?','कोई बात नहीं। क्या आप पार्सल फिर से मँगवाना चाहेंगे?','பரவாயில்லை. பார்சலை மீண்டும் அனுப்பலாமா?','Koi baat nahi. Parcel dobara bhejein?') if not c.get('proposal') else tr('Nothing has changed yet. You can confirm or choose Change.','अभी कोई बदलाव नहीं हुआ। पुष्टि करें या बदलें चुनें।','இன்னும் மாற்றம் செய்யவில்லை. உறுதி செய்யலாம் அல்லது மாற்றலாம்.','Abhi kuch change nahi hua. Confirm ya Change chuniye.')
    elif re.search(r'who (?:are you|is this)|kaun ho|कौन हो|யார் நீங்கள்',text):
        intro=tr('I’m Dellivery’s automated delivery assistant.','मैं डेलिवरी का डिजिटल सहायक हूँ।','நான் டெல்லிவரியின் தானியங்கி உதவியாளர்.','Main Dellivery ka digital assistant hoon.')
    elif re.search(r'where.*(?:order|parcel|package|delivery)|track my|kahan|कहाँ|कहां|எங்கே|எங்க இருக்கு',text):
        intro=tr('The last delivery attempt failed. I can’t see the courier’s live location.','पिछली डिलीवरी नहीं हो पाई। मेरे पास कुरियर की लाइव लोकेशन नहीं है।','கடைசி விநியோக முயற்சி நிறைவேறவில்லை. தற்போது கூரியர் இருக்கும் இடத்தை என்னால் பார்க்க முடியாது.','Pichhli delivery nahi ho paayi. Mere paas courier ki live location nahi hai.')
    elif re.fullmatch(r'help|help me|can you help me|what can you do|madad|मदद|உதவி|i don t understand|samajh nahi aaya',text):
        intro=tr('Let’s take it one step at a time.','चलिए, एक बार में एक बात करते हैं।','ஒவ்வொரு படியாகப் பார்க்கலாம்.','Chaliye, ek ek karke dekhte hain.')
    else: return None
    p=c.get('proposal',{})
    if p.get('action')=='reattempt':
        label=tr(['morning','afternoon','evening'],['सुबह','दोपहर','शाम'],['காலை','மதியம்','மாலை'],['subah','dopahar','shaam'])[['morning','afternoon','evening'].index(p['slot'])]
        follow=tr('Still want this slot?','यही समय रखें?','இந்த நேரம் சரியா?','Ye slot theek hai?')+' '+p['date']+' · '+label
    elif p:
        # Never let a casual yes following a greeting authorize an old return or payment.
        c.pop('proposal',None)
        follow=tr('What would you like to change about the delivery?','डिलीवरी में क्या बदलना चाहेंगे?','விநியோகத்தில் என்ன மாற்ற விரும்புகிறீர்கள்?','Delivery mein kya badalna hai?')
    elif c.get('slot'):
        follow=tr('I’ve kept your time preference. Which day suits you?','समय याद है। किस दिन आएँ?','நேரத்தைக் குறித்துள்ளேன். எந்த நாள் வசதி?','Time yaad hai. Kaunsa din theek hai?')
    elif c.get('delivery_date'):
        follow=tr('Would you prefer morning, afternoon or evening?','सुबह, दोपहर या शाम?','காலை, மதியம் அல்லது மாலை?','Subah, dopahar ya shaam?')
    elif c.get('draft'):
        follow=tr('I just need the six-digit PIN.','बस छह अंकों का पिन चाहिए।','ஆறு இலக்க பின் மட்டும் தேவை.','Bas 6 digit PIN chahiye.')
    elif c.get('hellos',0)%2==0:
        follow=tr('What happened with your parcel?','आपके पार्सल में क्या दिक्कत हुई?','உங்கள் பார்சலில் என்ன சிக்கல்?','Parcel ke saath kya dikkat hui?')
    else:
        follow=tr('Would you like another attempt, or do you need help with something else?','फिर से डिलीवरी चाहिए या किसी और चीज़ में मदद करूँ?','மீண்டும் அனுப்பலாமா, அல்லது வேறு உதவி வேண்டுமா?','Dobara delivery chahiye ya kuch aur help karun?')
    c['offered_retry']=not bool(c.get('proposal') or c.get('draft'))
    return intro+' '+follow

def clarify(c,loc,model,safe):
    from llm import compose
    if c.get('slot') or c.get('delivery_date'):
        return loc(c,['I still have your preference. Do you want to keep it or change it?','आपकी पसंद याद है। उसे रखें या बदलें?','உங்கள் விருப்பத்தைக் குறித்துள்ளேன். வைத்துக்கொள்ளலாமா அல்லது மாற்றலாமா?','Aapki preference yaad hai. Rakhein ya badlein?'])
    openings=loc(c,[
        ['I’m listening.','Let’s sort this out.','I’m not quite sure what you mean.'],
        ['जी, बताइए।','चलिए, इसे सुलझाते हैं।','मैं ठीक से समझ नहीं पाया।'],
        ['சொல்லுங்கள்.','சரி, இதற்குத் தீர்வு காண்போம்.','எனக்குச் சரியாகப் புரியவில்லை.'],
        ['Ji, boliye.','Chaliye, isse solve karte hain.','Mujhe poori baat samajh nahi aayi.']])
    questions=loc(c,[
        ['What went wrong with the delivery?','Do you need a different time, an address correction or help paying?','What would you like me to do with the parcel?'],
        ['डिलीवरी में क्या दिक्कत हुई?','समय बदलना है, पता सुधारना है या भुगतान में मदद चाहिए?','आप पार्सल के लिए क्या करना चाहेंगे?'],
        ['விநியோகத்தில் என்ன சிக்கல் ஏற்பட்டது?','நேரம் மாற்ற வேண்டுமா, முகவரி திருத்த வேண்டுமா அல்லது பணம் செலுத்த உதவி வேண்டுமா?','பார்சலை என்ன செய்ய விரும்புகிறீர்கள்?'],
        ['Delivery mein kya dikkat hui?','Time badalna hai, address theek karna hai ya payment mein help chahiye?','Parcel ke liye kya karna chahenge?']])
    c['inference']='Clarification requested' if model else None
    if model:
        result=compose(safe,openings,questions)
        if result:
            c['inference']='Qwen · clarification'
            return result
    return openings[2]+' '+questions[1]
