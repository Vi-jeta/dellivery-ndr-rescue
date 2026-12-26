"""Routing areas observed in the supplied COD pilot. Coverage still requires TMS."""
import re

PREFIXES={'Mumbai':'400','Delhi':'110','Bengaluru':'560','Jaipur':'302','Pune':'411',
          'Coimbatore':'641','Lucknow':'226','Hyderabad':'500','Chennai':'600','Patna':'800'}
ALIASES={'bangalore':'Bengaluru','new delhi':'Delhi','bombay':'Mumbai','madras':'Chennai'}
ALIASES.update({city.lower():city for city in PREFIXES})

def city_ok(data):
    city=ALIASES.get(data.get('city','').strip().lower())
    pin=str(data.get('pincode',''))
    if not city or not re.fullmatch('[1-9][0-9]{5}',pin) or not pin.startswith(PREFIXES[city]):
        return False
    # Detect explicit trailing city changes, without interpreting a street name as a city.
    for part in data.get('line1','').lower().split(','):
        named=ALIASES.get(part.strip())
        if named and named!=city: return False
    return True

def correction(c):
    city=c['city']
    if city.lower().strip() not in ALIASES:
        return {'hi':'इस शहर की जाँच टीम करेगी।','ta':'இந்த நகரை எங்கள் குழு சரிபார்க்கும்.','hinglish':'Team is city ko verify karegi.'}.get(c.get('language'),'The desk needs to verify this city.')
    return {'hi':f'पता और पिन {city} से मेल नहीं खाते। सही पिन या पूरा पता भेजें।',
            'ta':f'முகவரியும் பின் எண்ணும் {city} நகருடன் பொருந்தவில்லை. சரியான பின் அல்லது முழு முகவரியை அனுப்பவும்.',
            'hinglish':f'Address aur PIN {city} se match nahi karte. Sahi PIN ya poora address bhejein.'}.get(c.get('language'),f'The address and PIN don’t match {city}. Please send the correct PIN or full address.')
