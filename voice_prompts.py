"""Generate offline telephone prompts at image build time. No customer data."""
import subprocess
from pathlib import Path

PROMPTS={
'en':('en','Hello, this is Dellivery. We missed you. Press one to arrange another delivery in chat, two for help from our team, or three to end the call.'),
'hi':('hi','नमस्ते। आपकी डिलीवरी नहीं हो पाई। चैट में दोबारा डिलीवरी के लिए एक दबाएँ। सहायता के लिए दो दबाएँ। कॉल बंद करने के लिए तीन दबाएँ।'),
'ta':('ta','வணக்கம். உங்கள் பார்சலை வழங்க முடியவில்லை. மீண்டும் அனுப்ப ஒன்றை அழுத்தவும். உதவிக்கு இரண்டை அழுத்தவும். அழைப்பை முடிக்க மூன்றை அழுத்தவும்.'),
'hinglish':('hi','नमस्ते। आपकी डिलीवरी मिस हो गई। चैट में री डिलीवरी के लिए वन दबाएँ। हेल्प के लिए टू दबाएँ। कॉल एंड करने के लिए थ्री दबाएँ।')}
if __name__=='__main__':
    for lang,(voice,text) in PROMPTS.items():
        path=Path('prompt-'+lang+'.wav')
        subprocess.run(['espeak-ng','-v',voice,'-s','145','-w',str(path),text],check=True)
        assert path.stat().st_size>20000
