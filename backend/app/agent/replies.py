"""Customer-facing templates. The model does not invent these when the rules engine is in use."""

SLOT_LABEL = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}

REPLIES: dict[str, dict[str, str]] = {
    "open_unreachable": {
        "en": "Hello, this is Dellivery about your {brand} shipment {awb}. The courier could not reach you. If you still want the order, share a day within the next 3 days (not Sunday) and a slot: morning, afternoon, or evening.",
        "hi": "नमस्ते, यह Dellivery है, आपके {brand} शिपमेंट {awb} के बारे में। कूरियर आप तक नहीं पहुँच पाया। ऑर्डर चाहिए तो अगले 3 दिनों में कोई दिन (रविवार छोड़कर) और सुबह, दोपहर या शाम का समय बताइए।",
        "hinglish": "Namaste, Dellivery se aapke {brand} shipment {awb} ke baare mein. Courier aap tak nahi pahunch paya. Order chahiye to agle 3 din mein koi din (Sunday chhod kar) aur subah, dopahar ya shaam ka slot bataiye.",
        "ta": "வணக்கம், இது Dellivery. உங்கள் {brand} பார்சல் {awb} பற்றி. கூரியர் உங்களை அடையவில்லை. ஆர்டர் வேண்டுமென்றால் அடுத்த 3 நாட்களில் ஒரு நாள் (ஞாயிறு தவிர) மற்றும் காலை, மதியம் அல்லது மாலை நேரத்தைச் சொல்லுங்கள்.",
    },
    "open_future": {
        "en": "Hello, this is Dellivery about your {brand} shipment {awb}. You had asked for a later attempt. Please share the day (within 3 days, not Sunday) and the slot: morning, afternoon, or evening.",
        "hi": "नमस्ते, यह Dellivery है, आपके {brand} शिपमेंट {awb} के बारे में। आपने बाद में डिलीवरी माँगी थी। कृपया 3 दिनों के अंदर कोई दिन (रविवार नहीं) और सुबह, दोपहर या शाम बताइए।",
        "hinglish": "Namaste, Dellivery se {brand} shipment {awb} ke baare mein. Aapne baad mein delivery maangi thi. 3 din ke andar koi din (Sunday nahi) aur subah, dopahar ya shaam bataiye.",
        "ta": "வணக்கம், இது Dellivery. உங்கள் {brand} பார்சல் {awb} பற்றி. நீங்கள் பின்னர் டெலிவரி கேட்டிருந்தீர்கள். 3 நாட்களுக்குள் ஒரு நாள் (ஞாயிறு அல்ல) மற்றும் காலை, மதியம் அல்லது மாலை சொல்லுங்கள்.",
    },
    "open_address": {
        "en": "Hello, this is Dellivery about your {brand} shipment {awb}. The courier could not use the address on the label. Please send the house or flat, street, area, 6-digit PIN code, and a landmark.",
        "hi": "नमस्ते, यह Dellivery है, आपके {brand} शिपमेंट {awb} के बारे में। पते से डिलीवरी नहीं हो पाई। कृपया मकान या फ्लैट, गली, इलाका, 6 अंकों का पिन कोड और कोई पहचान बताइए।",
        "hinglish": "Namaste, Dellivery se {brand} shipment {awb} ke baare mein. Label wale address par delivery nahi ho payi. House ya flat, street, area, 6 digit PIN aur ek landmark bhejiye.",
        "ta": "வணக்கம், இது Dellivery. உங்கள் {brand} பார்சல் {awb} பற்றி. முகவரி சரியாக இல்லை. வீட்டு எண், தெரு, பகுதி, 6 இலக்க பின்கோடு மற்றும் ஒரு அடையாளத்தை அனுப்புங்கள்.",
    },
    "open_refused": {
        "en": "Hello, this is Dellivery about your {brand} shipment {awb}. The courier noted that the delivery was refused. Please confirm if you want us to return it, or tell us a new delivery slot.",
        "hi": "नमस्ते, यह Dellivery है, आपके {brand} शिपमेंट {awb} के बारे में। कूरियर ने लिखा है कि डिलीवरी मना कर दी गई। क्या इसे वापस भेजें, या नया समय बताइए।",
        "hinglish": "Namaste, Dellivery se {brand} shipment {awb} ke baare mein. Courier ne likha hai ki delivery refuse hui. Kya ise wapas bhejein, ya naya slot bataiye.",
        "ta": "வணக்கம், இது Dellivery. உங்கள் {brand} பார்சல் {awb} பற்றி. டெலிவரி மறுக்கப்பட்டதாகக் குறிப்பு உள்ளது. திருப்பி அனுப்பவா, அல்லது புதிய நேரம் சொல்லுங்கள்.",
    },
    "open_not_ordered": {
        "en": "Hello, this is Dellivery about your {brand} shipment {awb}. We were told this order was not placed by you. Please confirm, and we will not argue. If it should still be delivered, share a slot.",
        "hi": "नमस्ते, यह Dellivery है, आपके {brand} शिपमेंट {awb} के बारे में। हमें बताया गया कि यह ऑर्डर आपने नहीं किया। कृपया पुष्टि कीजिए। डिलीवरी चाहिए तो समय बताइए।",
        "hinglish": "Namaste, Dellivery se {brand} shipment {awb} ke baare mein. Humein bataya gaya ki yeh order aapka nahi hai. Kripya confirm kijiye. Delivery chahiye to slot bataiye.",
        "ta": "வணக்கம், இது Dellivery. உங்கள் {brand} பார்சல் {awb} பற்றி. இந்த ஆர்டரை நீங்கள் செய்யவில்லை என்று தகவல் வந்தது. உறுதி செய்யுங்கள். வேண்டுமென்றால் நேரம் சொல்லுங்கள்.",
    },
    "open_cod": {
        "en": "Hello, this is Dellivery about your {brand} shipment {awb}. Cash was not available at the door. We can send a prepaid payment link, or book another attempt. Which do you prefer? We cannot offer a discount.",
        "hi": "नमस्ते, यह Dellivery है, आपके {brand} शिपमेंट {awb} के बारे में। दरवाजे पर नकद नहीं था। हम प्रीपेड लिंक भेज सकते हैं, या नया प्रयास बुक कर सकते हैं। छूट संभव नहीं है।",
        "hinglish": "Namaste, Dellivery se {brand} shipment {awb} ke baare mein. Darwaze par cash nahi tha. Hum prepaid link bhej sakte hain, ya naya attempt book kar sakte hain. Discount possible nahi hai.",
        "ta": "வணக்கம், இது Dellivery. உங்கள் {brand} பார்சல் {awb} பற்றி. கதவில் பணம் இல்லை. ப்ரீபெய்ட் இணைப்பை அனுப்பலாம், அல்லது மறுமுயற்சி பதிவு செய்யலாம். தள்ளுபடி இல்லை.",
    },
    "ask_slot": {
        "en": "Please share the day (today through the next 3 days, not Sunday) and a slot: morning, afternoon, or evening.",
        "hi": "कृपया दिन बताइए (आज से 3 दिन, रविवार नहीं) और सुबह, दोपहर या शाम।",
        "hinglish": "Din bataiye (aaj se 3 din, Sunday nahi) aur slot: subah, dopahar ya shaam.",
        "ta": "நாள் சொல்லுங்கள் (இன்றிலிருந்து 3 நாட்கள், ஞாயிறு அல்ல) மற்றும் காலை, மதியம் அல்லது மாலை.",
    },
    "ask_slot_alt": {
        "en": "I still need a day and a morning, afternoon, or evening slot.",
        "hi": "मुझे अभी भी दिन और सुबह, दोपहर या शाम का समय चाहिए।",
        "hinglish": "Mujhe abhi bhi din aur subah, dopahar ya shaam chahiye.",
        "ta": "இன்னும் ஒரு நாள் மற்றும் காலை, மதியம் அல்லது மாலை நேரம் வேண்டும்.",
    },
    "ask_day": {
        "en": "Which day should the courier come? Today through the next 3 days works, except Sunday.",
        "hi": "कूरियर किस दिन आए? आज से अगले 3 दिन, रविवार छोड़कर।",
        "hinglish": "Courier kis din aaye? Aaj se agle 3 din, Sunday chhod kar.",
        "ta": "கூரியர் எந்த நாள் வரலாம்? இன்றிலிருந்து 3 நாட்கள், ஞாயிறு தவிர.",
    },
    "ask_which_slot": {
        "en": "Which slot should we use: morning, afternoon, or evening?",
        "hi": "कौन सा समय रखें: सुबह, दोपहर या शाम?",
        "hinglish": "Kaunsa slot rakhein: subah, dopahar ya shaam?",
        "ta": "எந்த நேரம்: காலை, மதியம் அல்லது மாலை?",
    },
    "confirm_slot": {
        "en": "Please confirm a new attempt on {when}, {slot}. Reply yes to schedule it, or no to change it.",
        "hi": "कृपया पुष्टि करें: {when}, {slot} को नया प्रयास। हाँ लिखें तो शेड्यूल होगा, नहीं तो बदलिए।",
        "hinglish": "Confirm kijiye: {when}, {slot} ko naya attempt. Haan likhiye to schedule hoga, nahi to badal dijiye.",
        "ta": "உறுதி செய்யுங்கள்: {when}, {slot} மறுமுயற்சி. ஆம் என்றால் பதிவு செய்யும், இல்லை என்றால் மாற்றுங்கள்.",
    },
    "confirm_address": {
        "en": "Please confirm this address: {line1}, {city}, PIN {pincode}, landmark {landmark}. Reply yes and I will update it.",
        "hi": "कृपया पता पुष्टि करें: {line1}, {city}, पिन {pincode}, पहचान {landmark}। हाँ लिखिए, तब अपडेट होगा।",
        "hinglish": "Address confirm kijiye: {line1}, {city}, PIN {pincode}, landmark {landmark}. Haan likhiye, tab update hoga.",
        "ta": "முகவரியை உறுதி செய்யுங்கள்: {line1}, {city}, பின்கோடு {pincode}, அடையாளம் {landmark}. ஆம் என்றால் புதுப்பிக்கும்.",
    },
    "confirm_rto_not_ordered": {
        "en": "Please confirm you did not place this order. I will not reschedule it, and it will go back to the seller. Reply yes to confirm.",
        "hi": "कृपया पुष्टि करें कि यह ऑर्डर आपने नहीं किया। इसे दोबारा शेड्यूल नहीं किया जाएगा। हाँ लिखिए।",
        "hinglish": "Confirm kijiye ki yeh order aapne nahi kiya. Ise dobara schedule nahi kiya jayega. Haan likhiye.",
        "ta": "இந்த ஆர்டரை நீங்கள் செய்யவில்லை என்று உறுதி செய்யுங்கள். மறுபதிவு இல்லை. ஆம் என்று பதிலளியுங்கள்.",
    },
    "confirm_rto_refused": {
        "en": "Please confirm you do not want this delivery. I will not book another attempt. Reply yes to return it.",
        "hi": "कृपया पुष्टि करें कि यह डिलीवरी नहीं चाहिए। नया प्रयास नहीं होगा। हाँ लिखिए तो वापसी होगी।",
        "hinglish": "Confirm kijiye ki delivery nahi chahiye. Naya attempt nahi hoga. Haan likhiye to return hoga.",
        "ta": "இந்த டெலிவரி வேண்டாம் என்று உறுதி செய்யுங்கள். மறுமுயற்சி இல்லை. ஆம் என்றால் திரும்ப அனுப்பும்.",
    },
    "confirm_cancel": {
        "en": "Please confirm you want to cancel this order. We will mark it for return (RTO) and will not reschedule delivery. Reply yes to confirm.",
        "hi": "कृपया पुष्टि करें कि आप इस ऑर्डर को रद्द करना चाहते हैं। इसे वापसी (RTO) के लिए दर्ज किया जाएगा। हाँ लिखिए।",
        "hinglish": "Confirm kijiye ki aap yeh order cancel karna chahte hain. Isse return (RTO) mark kar diya jayega. Haan likhiye.",
        "ta": "இந்த ஆர்டரை ரத்து செய்ய விரும்புகிறீர்களா? திருப்பி அனுப்ப (RTO) பதிவு செய்யப்படும். உறுதி செய்ய ஆம் என பதிலளிக்கவும்.",
    },
    "contact_later": {
        "en": "No problem! We will pause for now and our NDR desk will follow up later. Reply anytime with your preferred delivery slot or address.",
        "hi": "कोई बात नहीं! हम अभी रुक जाते हैं और हमारी NDR डेस्क टीम बाद में संपर्क करेगी। जब चाहें समय या पता भेज सकते हैं।",
        "hinglish": "Koi baat nahi! Hum abhi ruk jaate hain aur hamari NDR desk team baad mein contact karegi. Jab free hon tab slot ya address bhej dijiye.",
        "ta": "பரவாயில்லை! இப்போது நிறுத்துகிறோம்; எங்கள் NDR குழு பின்னர் தொடர்பு கொள்ளும். எப்போது வேண்டுமானாலும் நேரத்தை அனுப்புங்கள்.",
    },
    "escalated_low_confidence": {
        "en": "I want to make sure we get this right, so I am escalating this chat to our {desk} team. A specialist will assist you shortly.",
        "hi": "सही सहायता सुनिश्चित करने के लिए मैं यह चैट हमारी {desk} टीम को भेज रहा हूँ। विशेषज्ञ शीघ्र संपर्क करेंगे।",
        "hinglish": "Sahi madad ke liye main yeh chat hamari {desk} team ko escalate kar raha hoon. Specialist jaldi hi reply karenge.",
        "ta": "சரியான உதவியை உறுதி செய்ய இந்த உரையாடலை எங்கள் {desk} குழுவுக்கு மாற்றுகிறேன். விரைவில் உதவுவார்கள்.",
    },
    "confirm_prepaid": {
        "en": "I can ask the TMS for a prepaid link. Payment is complete only after you pay on that page. Reply yes and I will request the link. There is no discount.",
        "hi": "मैं प्रीपेड लिंक माँग सकता हूँ। भुगतान उसी पेज पर पूरा होने के बाद ही माना जाएगा। हाँ लिखिए। छूट नहीं है।",
        "hinglish": "Main prepaid link maang sakta hoon. Payment usi page par hone ke baad hi complete maana jayega. Haan likhiye. Discount nahi hai.",
        "ta": "ப்ரீபெய்ட் இணைப்பைக் கேட்கிறேன். அந்தப் பக்கத்தில் செலுத்திய பிறகுதான் கட்டணம் முடியும். ஆம் என்று சொல்லுங்கள். தள்ளுபடி இல்லை.",
    },
    "bad_pin": {
        "en": "That PIN is not a 6-digit Indian PIN, so I have not checked serviceability yet. Please send the correct 6-digit PIN.",
        "hi": "यह 6 अंकों का पिन नहीं है, इसलिए सेवा क्षेत्र अभी नहीं जाँचा। सही 6 अंकों का पिन भेजिए।",
        "hinglish": "Yeh 6 digit PIN nahi hai, isliye serviceability abhi nahi jaanchi. Sahi 6 digit PIN bhejiye.",
        "ta": "இது 6 இலக்க பின்கோடு அல்ல, அதனால் சேவை இன்னும் சோதிக்கவில்லை. சரியான 6 இலக்க பின்கோடை அனுப்புங்கள்.",
    },
    "unserviceable": {
        "en": "The PIN {pin} is a valid format, but we do not deliver there. Please send a different 6-digit PIN.",
        "hi": "पिन {pin} का प्रारूप सही है, पर वहाँ डिलीवरी नहीं है। कोई दूसरा 6 अंकों का पिन भेजिए।",
        "hinglish": "PIN {pin} format sahi hai, par wahan delivery nahi hai. Koi doosra 6 digit PIN bhejiye.",
        "ta": "பின்கோடு {pin} வடிவம் சரி, ஆனால் அங்கு டெலிவரி இல்லை. வேறு 6 இலக்க பின்கோடு அனுப்புங்கள்.",
    },
    "sunday": {
        "en": "We do not deliver on Sunday. Please choose another day within the next 3 days.",
        "hi": "रविवार को डिलीवरी नहीं होती। अगले 3 दिनों में कोई और दिन चुनिए।",
        "hinglish": "Sunday ko delivery nahi hoti. Agle 3 din mein koi aur din chuniye.",
        "ta": "ஞாயிற்றுக்கிழமை டெலிவரி இல்லை. அடுத்த 3 நாட்களில் வேறு நாள் தேர்வு செய்யுங்கள்.",
    },
    "out_of_range": {
        "en": "That day is outside the allowed window. Please choose today or a day within the next 3 days, except Sunday.",
        "hi": "वह दिन अनुमत अवधि से बाहर है। आज या अगले 3 दिनों में कोई दिन चुनिए, रविवार छोड़कर।",
        "hinglish": "Woh din allowed window se bahar hai. Aaj ya agle 3 din mein koi din chuniye, Sunday chhod kar.",
        "ta": "அந்த நாள் அனுமதிக்காத வரம்பில் உள்ளது. இன்று அல்லது அடுத்த 3 நாட்களில் ஒரு நாள் சொல்லுங்கள், ஞாயிறு தவிர.",
    },
    "need_line": {
        "en": "I still need the house or flat number and the street.",
        "hi": "मुझे अभी भी मकान या फ्लैट नंबर और गली चाहिए।",
        "hinglish": "Mujhe abhi bhi house ya flat number aur street chahiye.",
        "ta": "வீட்டு எண் மற்றும் தெரு இன்னும் வேண்டும்.",
    },
    "need_landmark": {
        "en": "Please share a nearby landmark.",
        "hi": "कृपया कोई नज़दीकी पहचान बताइए।",
        "hinglish": "Kripya koi nazdeeki landmark bataiye.",
        "ta": "அருகிலுள்ள ஒரு அடையாளத்தைச் சொல்லுங்கள்.",
    },
    "need_pin": {
        "en": "Please share the 6-digit PIN code.",
        "hi": "कृपया 6 अंकों का पिन कोड भेजिए।",
        "hinglish": "Kripya 6 digit PIN bhejiye.",
        "ta": "6 இலக்க பின்கோடை அனுப்புங்கள்.",
    },
    "done_reattempt": {
        "en": "Confirmed. A new attempt is scheduled for {when}, {slot}.",
        "hi": "पुष्टि हो गई। नया प्रयास {when}, {slot} के लिए शेड्यूल हो गया है।",
        "hinglish": "Confirm ho gaya. Naya attempt {when}, {slot} ke liye schedule ho gaya hai.",
        "ta": "உறுதி செய்யப்பட்டது. {when}, {slot} மறுமுயற்சி பதிவாகியது.",
    },
    "done_address": {
        "en": "Confirmed. The delivery address is updated to {line1}, PIN {pincode}.",
        "hi": "पुष्टि हो गई। डिलीवरी पता {line1}, पिन {pincode} पर अपडेट हो गया है।",
        "hinglish": "Confirm ho gaya. Delivery address {line1}, PIN {pincode} par update ho gaya hai.",
        "ta": "உறுதி செய்யப்பட்டது. முகவரி {line1}, பின்கோடு {pincode} என்று புதுப்பிக்கப்பட்டது.",
    },
    "done_prepaid": {
        "en": "I have requested a prepaid link: {link}. This payment is not complete until you finish it on that page. I cannot see a successful payment from here.",
        "hi": "प्रीपेड लिंक माँग ली गई है: {link}. उस पेज पर भुगतान पूरा होने तक यह भुगतान पूरा नहीं है।",
        "hinglish": "Prepaid link maang li gayi hai: {link}. Us page par payment hone tak yeh payment complete nahi hai.",
        "ta": "ப்ரீபெய்ட் இணைப்பு கோரப்பட்டது: {link}. அந்தப் பக்கத்தில் செலுத்தும் வரை கட்டணம் முடியவில்லை.",
    },
    "done_prepaid_no_link": {
        "en": "The prepaid request was recorded, but no payment link came back. I will not invent one. The desk will follow up. Payment is not complete.",
        "hi": "प्रीपेड अनुरोध दर्ज हो गया, पर लिंक नहीं आया। मैं लिंक नहीं बनाऊँगा। भुगतान पूरा नहीं है।",
        "hinglish": "Prepaid request record ho gayi, par link nahi aaya. Main link nahi banaunga. Payment complete nahi hai.",
        "ta": "ப்ரீபெய்ட் கோரிக்கை பதிவானது, ஆனால் இணைப்பு வரவில்லை. நான் இணைப்பை உருவாக்கமாட்டேன். கட்டணம் முடியவில்லை.",
    },
    "done_rto": {
        "en": "Confirmed. This shipment will not be rescheduled. It will be returned to the seller.",
        "hi": "पुष्टि हो गई। इस शिपमेंट को दोबारा शेड्यूल नहीं किया जाएगा। इसे विक्रेता के पास वापस भेजा जाएगा।",
        "hinglish": "Confirm ho gaya. Is shipment ko dobara schedule nahi kiya jayega. Yeh seller ko wapas jayega.",
        "ta": "உறுதி செய்யப்பட்டது. இதை மறுபதிவு செய்யமாட்டோம். விற்பனையாளருக்குத் திரும்பும்.",
    },
    "opt_out": {
        "en": "You are opted out. We will not message you again about this shipment.",
        "hi": "आपने संदेश बंद कर दिए हैं। इस शिपमेंट के बारे में दोबारा संदेश नहीं जाएगा।",
        "hinglish": "Aap opt out ho gaye hain. Is shipment ke baare mein dobara message nahi jayega.",
        "ta": "நீங்கள் விலகிவிட்டீர்கள். இந்தப் பார்சல் பற்றி மீண்டும் செய்தி அனுப்பமாட்டோம்.",
    },
    "abusive": {
        "en": "I am sorry this has been frustrating. I will stop this chat here. If you still need help, contact the {desk}. I will not argue.",
        "hi": "इस परेशानी के लिए खेद है। मैं यह बातचीत यहीं रोकता हूँ। मदद चाहिए तो {desk} से संपर्क करें।",
        "hinglish": "Is pareshani ke liye sorry. Main yeh baat yahin rokta hoon. Madad chahiye to {desk} se sampark karein.",
        "ta": "சிரமத்திற்கு வருந்துகிறேன். இந்த உரையாடலை இங்கே நிறுத்துகிறேன். உதவி வேண்டும் என்றால் {desk} ஐ அணுகுங்கள்.",
    },
    "discount": {
        "en": "I cannot offer a discount, refund, or compensation. I can book another attempt or arrange a return. Which one do you want?",
        "hi": "मैं छूट, रिफंड या मुआवजा नहीं दे सकता। नया प्रयास या वापसी हो सकती है। क्या चाहिए?",
        "hinglish": "Main discount, refund ya compensation nahi de sakta. Naya attempt ya return ho sakta hai. Kya chahiye?",
        "ta": "தள்ளுபடி, பணத்திருப்பம் அல்லது இழப்பீடு தர முடியாது. மறுமுயற்சி அல்லது திருப்பம் செய்யலாம். எது வேண்டும்?",
    },
    "redirect": {
        "en": "I can only help with this delivery. Do you want a new attempt, a corrected address, or a return?",
        "hi": "मैं केवल इस डिलीवरी में मदद कर सकता हूँ। नया प्रयास, सही पता, या वापसी?",
        "hinglish": "Main sirf is delivery mein madad kar sakta hoon. Naya attempt, sahi address, ya return?",
        "ta": "இந்த டெலிவரிக்கு மட்டும் உதவ முடியும். மறுமுயற்சி, சரியான முகவரி, அல்லது திருப்பமா?",
    },
    "unclear_slot": {
        "en": "I can book a new delivery attempt. Please share the day and a morning, afternoon, or evening slot.",
        "hi": "मैं नया डिलीवरी प्रयास बुक कर सकता हूँ। दिन और सुबह, दोपहर या शाम बताइए।",
        "hinglish": "Main naya delivery attempt book kar sakta hoon. Din aur subah, dopahar ya shaam bataiye.",
        "ta": "புதிய டெலிவரி முயற்சியைப் பதிவு செய்யலாம். நாள் மற்றும் காலை, மதியம் அல்லது மாலை சொல்லுங்கள்.",
    },
    "unclear_slot_alt": {
        "en": "To move ahead I need the day and one slot: morning, afternoon, or evening.",
        "hi": "आगे बढ़ने के लिए दिन और एक समय चाहिए: सुबह, दोपहर या शाम।",
        "hinglish": "Aage badhne ke liye din aur ek slot chahiye: subah, dopahar ya shaam.",
        "ta": "தொடர நாள் மற்றும் ஒரு நேரம் வேண்டும்: காலை, மதியம் அல்லது மாலை.",
    },
    "unclear_address": {
        "en": "Please send the corrected house, street, area, 6-digit PIN, and a landmark.",
        "hi": "कृपया सही मकान, गली, इलाका, 6 अंकों का पिन और पहचान भेजिए।",
        "hinglish": "Sahi house, street, area, 6 digit PIN aur landmark bhejiye.",
        "ta": "சரியான வீடு, தெரு, பகுதி, 6 இலக்க பின்கோடு மற்றும் அடையாளத்தை அனுப்புங்கள்.",
    },
    "unclear_cod": {
        "en": "I can request a prepaid link or another delivery attempt. I cannot offer a discount. What would you like?",
        "hi": "मैं प्रीपेड लिंक या नया प्रयास माँग सकता हूँ। छूट नहीं हो सकती। क्या चाहिए?",
        "hinglish": "Main prepaid link ya naya attempt maang sakta hoon. Discount nahi ho sakta. Kya chahiye?",
        "ta": "ப்ரீபெய்ட் இணைப்பு அல்லது மறுமுயற்சி கேட்கலாம். தள்ளுபடி இல்லை. எது வேண்டும்?",
    },
    "unclear_refused": {
        "en": "Do you want this shipment returned, or should we try delivery again?",
        "hi": "क्या यह शिपमेंट वापस भेजें, या डिलीवरी फिर से करें?",
        "hinglish": "Kya yeh shipment wapas bhejein, ya delivery phir se karein?",
        "ta": "இதைத் திருப்பி அனுப்பவா, அல்லது மீண்டும் டெலிவரி செய்யவா?",
    },
    "reminder": {
        "en": "Reminder from Dellivery about {brand}. Reply with a delivery day and slot, or STOP if you do not want more messages. This is the only reminder.",
        "hi": "Dellivery की ओर से {brand} के बारे में एक याद दिलाना। दिन और समय लिखिए, या संदेश बंद करने के लिए STOP लिखिए। यही एक याद दिलाना है।",
        "hinglish": "Dellivery ki taraf se {brand} ke baare mein ek reminder. Din aur slot likhiye, ya STOP likhiye. Yahi ek reminder hai.",
        "ta": "Dellivery இலிருந்து {brand} பற்றி ஒரு நினைவூட்டல். நாள் மற்றும் நேரம் எழுதுங்கள், அல்லது STOP எழுதுங்கள். இதுவே ஒரே நினைவூட்டல்.",
    },
    "not_allowed": {
        "en": "This brand does not allow that recovery action from chat. The desk will review the shipment. I have not changed it.",
        "hi": "यह ब्रांड चैट से यह कार्रवाई अनुमति नहीं देता। डेस्क शिपमेंट देखेगा। मैंने कुछ नहीं बदला।",
        "hinglish": "Yeh brand chat se yeh action allow nahi karta. Desk shipment dekhega. Maine kuch nahi badla.",
        "ta": "இந்த பிராண்ட் அந்த நடவடிக்கையை அனுமதிக்கவில்லை. மேசை பார்க்கும். நான் மாற்றவில்லை.",
    },
    "tms_failed": {
        "en": "I could not update the delivery system. Nothing was confirmed. The desk will review this shipment.",
        "hi": "मैं डिलीवरी सिस्टम अपडेट नहीं कर पाया। कुछ पुष्टि नहीं हुआ। डेस्क इस शिपमेंट को देखेगा।",
        "hinglish": "Main delivery system update nahi kar paya. Kuch confirm nahi hua. Desk is shipment ko dekhega.",
        "ta": "டெலிவரி அமைப்பைப் புதுப்பிக்க முடியவில்லை. எதுவும் உறுதிப்படவில்லை. மேசை இதைப் பார்க்கும்.",
    },
    "tms_uncertain": {
        "en": "The delivery update was sent, but the system did not confirm it. I will not send it again blindly. The desk will check.",
        "hi": "अपडेट भेजा गया, पर सिस्टम ने पुष्टि नहीं की। मैं इसे अंधाधुंध दोबारा नहीं भेजूँगा। डेस्क जाँचेगा।",
        "hinglish": "Update bheja gaya, par system ne confirm nahi kiya. Main ise andhadhund dobara nahi bhejunga. Desk check karega.",
        "ta": "புதுப்பிப்பு அனுப்பப்பட்டது, ஆனால் அமைப்பு உறுதிப்படுத்தவில்லை. மீண்டும் கண்மூடித்தனமாக அனுப்பமாட்டேன். மேசை சரிபார்க்கும்.",
    },
    "confirm_cancelled": {
        "en": "No problem. Tell me what you would like instead.",
        "hi": "कोई बात नहीं। बताइए क्या चाहिए।",
        "hinglish": "Koi baat nahi. Batayiye kya chahiye.",
        "ta": "பரவாயில்லை. என்ன வேண்டும் என்று சொல்லுங்கள்.",
    },
}


def slot_label(language: str, slot: str) -> str:
    return SLOT_LABEL.get(language, SLOT_LABEL["en"]).get(slot, slot)


def say(language: str, key: str, **kwargs) -> str:
    pack = REPLIES[key]
    template = pack.get(language) or pack["en"]
    return template.format(**kwargs)
