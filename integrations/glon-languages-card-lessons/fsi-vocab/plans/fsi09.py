"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 9: on the telephone (pp. 200-221).

Mr Cheung phones Mrs Lee; the servant answers, says she has gone out, takes a
message and his number. The grammar is 咗 (an action done), 噃 (that's
definite), 嘅 as possessive, 話…? 'did you say…?', 等我…先 'let me … first',
要 'going to' versus 想 'would like to' versus 鍾意 'like', 返 + place, and
approximate times and amounts (點零, 咁上下).
Source sections: Basic Conversation, Pronunciation (not converted), Notes 1-9,
Drills 1-12, Say It in Cantonese.
"""
CHAPTER = 9
UNIT = {
    "mainUnitId": "main-1", "number": 9, "title": "FSI 9 — On the telephone",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 9, "sourcePages": "200-221",
    "description": ("Vocabulary-first conversion of FSI Lesson 9: making and answering telephone calls, taking a "
                    "message, saying someone has gone out, and whose something is. Covers the Basic "
                    "Conversation, Notes 1-9, Drills 1-12 and Say It in Cantonese."),
}

WORDS = {
    "呢": ("ni1", "this (before a measure word)", "determiner"),
    "零": ("ling4", "zero", "number"),
    "打": ("daa2", "hit; (with telephone) make a call", "verb"),
    "話": ("waa6", "say; tell", "verb"),
    "嚟": ("lai4", "come; (after a verb) towards here", "verb"),
    "工人": ("gung1 jan4", "servant; domestic helper", "noun", "FSI gùngyàhn 'servant, laborer'."),
    "喂": ("wai2", "hello (on the telephone)", "interjection", "FSI wéi."),
    "搵": ("wan2", "look for; (on the phone) want to speak to", "verb"),
    "邊位": ("bin1 wai2", "who (polite)", "pronoun"),
    "叫": ("giu3", "ask, tell (someone to do something); call", "verb"),
    "聽": ("teng1", "listen; hear", "verb"),
    "電話": ("din6 waa2", "telephone", "noun"),
    "聽電話": ("teng1 din6 waa2", "answer the phone; come to the phone", "verb"),
    "話|waa2": ("waa2", "particle: did you say…? (asking someone to repeat)", "particle",
               "FSI wá, the echo-question final. Character as commonly written; tutor to confirm."),
    "清楚": ("cing1 co2", "clear; clearly", "adjective"),
    "大聲": ("daai6 seng1", "loud; loudly", "adjective"),
    "街": ("gaai1", "street", "noun"),
    "去": ("heoi3", "go", "verb"),
    "屋企": ("uk1 kei2", "home", "noun"),
    "去街": ("heoi3 gaai1", "go out", "verb"),
    "咗": ("zo2", "verb suffix: has done, did (the action is accomplished)", "particle", "FSI -jó."),
    "貴姓": ("gwai3 sing3", "your (honourable) surname; who is calling, please?", "phrase",
           "FSI gwaising: 貴姓搵佢呀? 'who is calling her, please?'"),
    "張": ("zoeng1", "Cheung (surname)", "name"),
    "返嚟": ("faan1 lai4", "come back; return (here)", "verb"),
    "幾時": ("gei2 si4", "when?", "pronoun"),
    "零|leng4": ("leng4", "and a bit (after a time or amount)", "number",
                "FSI lèhng: 十二點零 'a little after twelve'. Different tone from 零 ling4 'zero'."),
    "或者": ("waak6 ze2", "perhaps; probably", "adverb", "FSI waahkjé."),
    "食晏": ("sik6 aan3", "have lunch", "verb", "FSI sihk aan / sihk ngaan."),
    "要": ("jiu3", "going to; intend to (definitely)", "verb"),
    "事": ("si6", "matter; business", "noun"),
    "打電話": ("daa2 din6 waa2", "make a phone call", "verb"),
    "知": ("zi1", "know (a fact)", "verb"),
    "攞": ("lo2", "fetch; go and get", "verb"),
    "等": ("dang2", "wait; let (someone do something)", "verb"),
    "先": ("sin1", "first (at the end: before anything else)", "adverb"),
    "搭": ("daap3", "connect; (of a phone line) put through", "verb"),
    "錯": ("co3", "wrong; mistaken", "adjective"),
    "線": ("sin3", "line (telephone line); thread", "noun"),
    "一陣": ("jat1 zan6", "a moment; a while", "noun", "FSI yātjahn (also yātján)."),
    "返": ("faan1", "go back, return (to a place you go to regularly)", "verb"),
    "工": ("gung1", "work; a job", "noun"),
    "出": ("ceot1", "go out; out", "verb"),
    "返工": ("faan1 gung1", "go to work", "verb"),
    "出街": ("ceot1 gaai1", "go out", "verb"),
    "返屋企": ("faan1 uk1 kei2", "go home", "verb"),
    "返學": ("faan1 hok6", "go to school", "verb"),
    "咁上下": ("gam3 soeng6 haa2", "approximately; about", "phrase", "FSI gamseuhnghá."),
    "半": ("bun3", "half; half past (after 點)", "number"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: who are you calling? (BC 1-6; Note 2) ------------------------------------
    s = Session(c, 9, 1, "Who are you calling?",
                "Answer the telephone, ask who the caller wants, and ask someone to speak up.",
                ["Say 'hello, who are you calling?'", "Ask for someone to come to the phone; ask the caller to speak louder."],
                ["唔該你叫 + person + 聽電話啦 'please ask … to come to the phone'.",
                 "話? at the end: 'did you say?'"])
    s.explain("FSI Lesson 9. Mr Cheung telephones Mrs Lee. The servant answers.",
              "Lesson nine. Mr Cheung telephones Mrs Lee, and the servant answers.")
    s.explain(*WORDS_FIRST)
    s.word("工人", "It means a servant, or a domestic helper.")
    s.word("喂", "It means hello, on the telephone.")
    s.word("搵", "It means look for. On the phone: want to speak to.")
    s.word("邊位", "It means who, politely.")
    s.build("喂 。 搵 邊位 呀 ？", "Hello. Who are you calling?")
    s.review("叫")
    s.review("聽")
    s.word("聽電話", "It means to come to the phone. Literally: listen to the telephone.")
    s.build("唔該 你 叫 李太 聽電話 啦 。", "Please ask Mrs Lee to come to the phone.")
    s.word("話|waa2", "At the end of a question it means: did you say?")
    s.build("搵 邊位 話|waa2 ？", "Who did you say you were looking for?")
    s.word("清楚", "It means clear, or clearly.")
    s.build("我 聽 唔 清楚 。", "I didn't hear clearly.")
    s.word("大聲", "It means loud, or loudly.")
    s.build("唔該 大聲 啲 啦 。", "Please speak louder.")
    s.explain("話? (waa2, rising) at the end asks the speaker to repeat: 搵邊位話? 'who did you say?' "
              "聽唔清楚 'can't hear clearly'. 大聲啲 'a bit louder'.",
              "This particle at the end asks someone to repeat: who did you say?",
              "Louder, with the measure word for a little: a bit louder, please.")
    s.listen("喂 。 搵 邊位 呀 ？", "Hello. Who are you calling?")
    s.explain(*ROLE)
    s.say("You are the servant. Answer the phone and ask who the caller wants.", "喂 。 搵 邊位 呀 ？",
          "Hello. Who are you calling?")
    s.say("You are Mr Cheung. Ask for Mrs Lee to come to the phone.", "唔該 你 叫 李太 聽電話 啦 。",
          "Please ask Mrs Lee to come to the phone.")
    s.say("As the servant, ask who he said, and say you didn't hear clearly.",
          "搵 邊位 話|waa2 ？ 我 聽 唔 清楚 。", "Who did you say? I didn't hear clearly.")
    s.say("Ask him to speak louder.", "唔該 大聲 啲 啦 。", "Please speak louder.")
    s.character("喂")
    s.character("搵")
    out.append(s)

    # ---- Session 2: she's gone out (BC 7-12; Notes 1, 2) --------------------------------------
    s = Session(c, 9, 2, "She's gone out",
                "Say someone has gone out, ask who is calling, and ask when she will be back.",
                ["Say 'she's gone out' and 'who is calling, please?'", "Ask 'when will she be back?'"],
                ["Verb + 咗: the action is done: 去咗街 'has gone out'.", "噃 at the end: that's definite."])
    s.explain("Mrs Lee is not at home.", "Mrs Lee is not at home.")
    s.explain(*WORDS_FIRST)
    s.word("街", "It means a street.")
    s.word("去", "It means go.")
    s.word("去街", "It means to go out. Literally: go to the street.")
    s.word("咗", "After a verb, it shows the action is done.")
    s.word("噃", "At the end it says: that is definite, I am telling you.")
    s.build("佢 去 咗 街 噃 。", "She's gone out.")
    s.explain("咗 (zo2) goes straight after the verb: 去咗街 'has gone out'. 噃 (bo3) at the end makes it definite: "
              "佢去咗街噃 'she's gone out, I'm afraid'.",
              "This suffix goes straight after the verb: has gone out.",
              "The particle at the end makes it definite: she has gone out, I am afraid.")
    s.word("貴姓", "It means your surname, politely. On the phone: who is calling?")
    s.build("貴姓 搵 佢 呀 ？", "Who is calling, please?")
    s.word("張", "It is a surname: Cheung.")
    s.build("姓 張 嘅 。", "My name is Cheung.")
    s.word("返嚟", "It means come back.")
    s.word("幾時", "It means when.")
    s.build("佢 幾時 返嚟 呀 ？", "When will she be back?")
    s.listen("佢 去 咗 街 噃 。", "She's gone out.")
    s.explain(*ROLE)
    s.say("As Mr Cheung, ask again for Mrs Lee.", "李太 。", "Mrs Lee.")
    s.say("As the servant, say she's gone out, and ask who is calling.", "佢 去 咗 街 噃 。 貴姓 搵 佢 呀 ？",
          "She's gone out. Who is calling, please?")
    s.say("As Mr Cheung, say your name is Cheung, and ask when she will be back.",
          "姓 張 嘅 。 佢 幾時 返嚟 呀 ？", "My name is Cheung. When will she be back?")
    s.character("街")
    s.character("張")
    out.append(s)

    # ---- Session 3: a message (BC 13-20; Notes 6, 8) -----------------------------------------
    s = Session(c, 9, 3, "Can I take a message?",
                "Say when someone will probably be back, ask what the call is about, and leave a message.",
                ["Say 'probably a little after twelve; she's coming home for lunch'.",
                 "Ask someone to call you back."],
                ["要 + verb = definitely going to.", "叫佢打電話畀我 'ask her to phone me'."])
    s.explain("The servant takes a message.", "The servant takes a message.")
    s.explain(*WORDS_FIRST)
    s.word("零|leng4", "After a time it means: and a bit. A little after twelve.")
    s.word("或者", "It means perhaps, or probably.")
    s.build("或者 十 二 點=w:點:clock 零|leng4 啦 。", "Probably a little after twelve.")
    s.word("食晏", "It means have lunch.")
    s.word("要", "Before a verb it means going to: she has decided to.", new_meaning=True)
    s.build("佢 要 返嚟 食晏 嘅 。", "She's going to come home for lunch.")
    s.word("事", "It means a matter, or business.")
    s.build("有 咩嘢 事 呀 ？", "What is it about? (May I take a message?)")
    s.word("打電話", "It means make a phone call.")
    s.build("打電話 畀 我", "phone me")
    s.build("咁|gam2 ， 佢 返嚟 ， 唔該 你 叫 佢 打電話 畀 張 先生 啦 。",
            "Well, when she comes back, please ask her to call Mr Cheung.")
    s.explain("要 + verb: the person has decided to do it (佢要返嚟食晏 'she's coming home for lunch'). "
              "想 + verb: would like to, but it may not happen. 打電話畀我 'phone me': 畀 marks who you phone.",
              "Going to, before a verb, means it has been decided: she is coming home for lunch.",
              "Would like to, instead, means it may not happen. Phone, give me, means phone me.")
    s.listen("有 咩嘢 事 呀 ？", "What is it about?")
    s.explain(*ROLE)
    s.say("As the servant, say probably a little after twelve: she is coming home for lunch.",
          "或者 十 二 點=w:點:clock 零|leng4 啦 。 佢 要 返嚟 食晏 嘅 。",
          "Probably a little after twelve. She's coming home for lunch.")
    s.say("Ask what it is about.", "有 咩嘢 事 呀 ？", "What is it about?")
    s.say("As Mr Cheung, say: well, when she comes back, please ask her to call Mr Cheung.",
          "咁|gam2 ， 佢 返嚟 ， 唔該 你 叫 佢 打電話 畀 張 先生 啦 。",
          "Well, when she comes back, please ask her to call Mr Cheung.")
    s.character("事")
    out.append(s)

    # ---- Session 4: let me get a pen (BC 21-30; Note 3) ---------------------------------------
    s = Session(c, 9, 4, "Let me get a pen",
                "Give and take a telephone number, and say you'll pass the message on.",
                ["Ask 'does she know your number?' and give yours.", "Say 'let me get a pen first' and 'I'll tell her'."],
                ["你嘅電話 'your telephone': 嘅 marks the owner.", "等我…先 'let me … first'.",
                 "話佢知 'tell her'."])
    s.explain("The servant writes down the number.", "The servant writes down the number.")
    s.explain(*WORDS_FIRST)
    s.word("知", "It means know, a fact.")
    s.build("佢 知 唔 知 你 嘅 電話 幾多 號 呀 ？", "Does she know your telephone number?")
    s.build("佢 唔知 㗎 。", "She doesn't know.")
    s.explain("嘅 after a person shows the owner: 你嘅電話 'your telephone', 我嘅 'mine'.",
              "After a person, this particle shows the owner: your telephone, mine.")
    s.word("攞", "It means fetch, or go and get.")
    s.word("等", "It means wait. Before a person: let them.")
    s.word("先", "At the end it means first, before anything else.")
    s.build("等 我 攞 枝 筆 先 啦 。", "Let me get a pen first.")
    s.build("喂 ， 幾多 號 話|waa2 ？", "Hello, what number did you say?")
    s.build("七 八 六 零 五 九 。", "786059.")
    s.build("好|hou2 ， 佢 返嚟 ， 我 話 佢 知 啦 。", "All right: when she comes back, I'll tell her.")
    s.build("好|hou2 ， 唔該 。", "Fine, thanks.")
    s.explain("等我攞枝筆先 'let me get a pen first': 等 + person = let them; 先 at the end = first. "
              "話佢知 'tell her': say, so that she knows.",
              "Wait, me, get a pen, first: let me get a pen first.",
              "Say, her, know: tell her.")
    s.listen("等 我 攞 枝 筆 先 啦 。", "Let me get a pen first.")
    s.explain(*ROLE)
    s.say("As the servant, ask if Mrs Lee knows his number.", "佢 知 唔 知 你 嘅 電話 幾多 號 呀 ？",
          "Does she know your telephone number?")
    s.say("As Mr Cheung, say she doesn't know.", "佢 唔知 㗎 。", "She doesn't know.")
    s.say("As the servant, say: let me get a pen first.", "等 我 攞 枝 筆 先 啦 。", "Let me get a pen first.")
    s.say("Ask what number he said.", "喂 ， 幾多 號 話|waa2 ？", "Hello, what number did you say?")
    s.say("As Mr Cheung, give the number seven eight six zero five nine.", "七 八 六 零 五 九 。", "786059.")
    s.say("As the servant, say you'll tell her when she comes back.", "好|hou2 ， 佢 返嚟 ， 我 話 佢 知 啦 。",
          "All right: when she comes back, I'll tell her.")
    s.character("知")
    s.character("等")
    out.append(s)

    # ---- Session 5: wrong number; gone to work (Drills 2, 3, 5, 6) -----------------------------
    s = Session(c, 9, 5, "Wrong number",
                "Handle a wrong number, ask a caller to wait, and say where someone has gone.",
                ["Say 'wrong number' and 'just a moment, please'.", "Say someone has gone to work, home, out or to school."],
                ["返 + place you usually go to: 返工, 返屋企, 返學.", "Verb + 咗 + object: 返咗工 'has gone to work'."])
    s.explain("Telephone talk: wrong numbers, waiting, and where people have gone.",
              "Telephone talk: wrong numbers, waiting, and where people have gone.")
    s.explain(*WORDS_FIRST)
    s.word("錯", "It means wrong, or mistaken.")
    s.word("線", "It means a line: a telephone line.")
    s.word("搭", "It means connect, or put through.")
    s.build("搭 錯 線 。", "Wrong number!")
    s.word("一陣", "It means a moment, or a while.")
    s.build("唔該 你 等 一陣 啦 。", "Just a moment, please.")
    s.word("返", "It means go back, to a place you go to regularly.")
    s.word("工", "It means work, or a job.")
    s.word("返工", "It means go to work.")
    s.build("佢 返 咗 工 噃 。", "I'm sorry, but he's gone to work.")
    s.word("出", "It means go out, or out.")
    s.word("出街", "It means go out.")
    s.build("佢 出 咗 街 噃 。", "I'm sorry, but she's gone out.")
    s.word("屋企", "It means home.")
    s.word("返屋企", "It means go home.")
    s.build("佢 返 咗 屋企 噃 。", "I'm sorry, but he's gone home.")
    s.word("返學", "It means go to school.")
    s.build("佢 返 咗 學 噃 。", "He's gone to school.")
    s.explain("返 'go back' is for places you go to regularly: 返工 'work', 返屋企 'home', 返學 'school'. "
              "咗 goes after the verb, before its object: 返咗工, 出咗街.",
              "Go back is used for places you go to regularly: work, home and school.",
              "The suffix for a finished action goes after the verb and before its object.")
    s.word("打", "It means hit. With the telephone: to phone.")
    s.word("嚟", "It means come. After a verb: towards here.")
    s.explain("再打嚟 'phone again, this way': call back. 再 'again' goes before the verb.",
              "Again, phone, come: call back.")
    s.build("等 一陣 再 打 嚟 啦 。", "Call back in a little while.")
    s.listen("搭 錯 線 。", "Wrong number!")
    s.explain(*ROLE)
    s.say("A caller asks for Mr Lee. He has gone to work.", "佢 返 咗 工 噃 。", "He's gone to work.")
    s.say("Ask the caller to wait a moment.", "唔該 你 等 一陣 啦 。", "Just a moment, please.")
    s.say("Ask for Mrs Ho to come to the phone.", "唔該 你 叫 何太 聽電話 啦 。", "Please ask Mrs Ho to come to the phone.")
    s.say("Say she's gone out, and ask who is calling.", "佢 出 咗 街 噃 。 貴姓 搵 佢 呀 ？",
          "She's gone out. Who is calling, please?")
    s.say("Tell him to call back later.", "等 一陣 再 打 嚟 啦 。", "Call back in a little while.")
    s.character("錯")
    out.append(s)

    # ---- Session 6: whose is it? like, want, going to (Notes 3-7; Drills 10-12) -----------------------
    s = Session(c, 9, 6, "Whose is this?",
                "Ask and say whose something is, and tell 鍾意, 想 and 要 apart.",
                ["Ask 'whose book is this?' and say 'it's mine'.", "Say what someone likes, would like, and is going to do."],
                ["邊個嘅? 'whose?'; 我嘅 'mine'.", "鍾意 'like', 想 'would like to', 要 'going to'."])
    s.explain("Whose is it, and what would you like?", "Whose is it, and what would you like?")
    s.build("呢 本 書 係 邊個 嘅 呀 ？", "Whose book is this?")
    s.build("係 我 嘅 。", "It's mine.")
    s.build("嗰 把 遮 係 邊個 㗎 ？", "Whose is that umbrella?")
    s.build("係 我 工人 嘅 。", "It's my servant's.")
    s.build("邊 枝 原子筆 係 你 嘅 呀 ？", "Which ballpoint pen is yours?")
    s.build("黑色 嗰 枝 。", "The black one.")
    s.explain("邊個嘅 'whose' versus 邊個 'which one': 邊個嘅朋友? 'whose friend?' 邊個朋友? 'which friend?' "
              "A few nouns take the owner directly: 我朋友, 我工人, 李小姐屋企.",
              "Who, plus the possessive particle, means whose. Without it: which one.",
              "A few nouns take the owner directly: my friend, my servant.")
    s.build("我 好|hou2 鍾意 飲 啤酒 。", "I like beer very much.")
    s.build("佢 想 飲 咩嘢 呀 ？", "What would he like to drink?")
    s.build("佢 鍾意 飲 咩嘢 呀 ？", "What does he like to drink? (What would he like?)")
    s.build("佢 唔 鍾意 飲 咖啡 。", "He doesn't like coffee.")
    s.build("佢 話 我 知 佢 想 返嚟 食晏 。", "She told me she was planning to come home for lunch.")
    s.build("佢 話 我 知 佢 要 返嚟 食晏 。", "She told me she was coming home for lunch.")
    s.explain("鍾意 'like' (in general), 想 'would like to' (maybe), 要 'going to' (decided). "
              "In a question, 鍾意飲咩嘢呀? is a polite way to ask what someone would like.",
              "Like, in general. Would like to, maybe. Going to, decided.",
              "In a question, like is a polite way to ask what someone wants.")
    s.listen("呢 本 書 係 邊個 嘅 呀 ？", "Whose book is this?")
    s.explain(*ROLE)
    s.say("Ask whose pencils these are.", "呢 啲 筆 係 邊個 嘅 呀 ？", "Whose pencils are these?")
    s.say("Say they are Miss Lee's.", "係 李 小姐 嘅 。", "They're Miss Lee's.")
    s.say("Ask which umbrella is yours.", "邊 把 遮 係 你 嘅 呀 ？", "Which umbrella is yours?")
    s.say("Say the bigger one.", "大 啲 嗰 把 。", "The bigger one.")
    s.say("Say he would like some coffee very much.", "佢 好|hou2 想 飲 咖啡 。", "He'd like to have some coffee very much.")
    out.append(s)

    # ---- Session 7: about seven o'clock; on the telephone (Drills 7-9; Say It) -------------------------
    s = Session(c, 9, 7, "On the telephone",
                "Give approximate times and prices, pass messages on, and run whole telephone calls.",
                ["Say 'about seven o'clock' and 'about ten dollars'.", "Take and leave telephone messages."],
                ["Number + 咁上下 = about.", "點半 = half past one: 一 is left out before 點半."])
    s.explain("Putting it together: about what time, and whole telephone calls.",
              "Putting it all together: about what time, and whole telephone calls.")
    s.word("咁上下", "After a number it means about, or approximately.")
    s.build("而家 七 點=w:點:clock 咁上下 啦 。", "It's about seven o'clock.")
    s.review("半")
    s.build("而家 點=w:點:clock 半 咁上下 啦 。", "It's about half past one.")
    s.build("呢 條 短褲 十 蚊 咁上下 啦 。", "These shorts are about ten dollars.")
    s.explain("咁上下 after a number makes it approximate. With 點半 'half past one', the 一 is left out: "
              "點半 alone means 1:30.",
              "About, after a number, makes it approximate. Half past one leaves out the word one.")
    s.build("叫 佢 返嚟 食晏 啦 。", "Tell her to come back for lunch.")
    s.listen("而家 七 點=w:點:clock 咁上下 啦 。", "It's about seven o'clock.")
    s.explain("Say it in Cantonese (FSI section V). On the telephone: you speak, then the other person responds.",
              "Say it in Cantonese. On the telephone: you speak first, then the other person responds.")
    s.say("Answer the phone: hello, who are you calling?", "喂 ， 搵 邊位 呀 ？", "Hello, who are you calling?")
    s.say("The caller asks for Mr Cheung to come to the phone.", "唔該 你 叫 張 先生 聽電話 啦 。",
          "Please ask Mr Cheung to come to the phone.")
    s.say("Say Mr Cheung is out, and ask what it is about.", "張 先生 出 咗 街 。 有 咩嘢 事 呀 ？",
          "Mr Cheung is out. What is it about?")
    s.say("The caller says his name is Wong, and asks Mr Cheung to call him when he gets back.",
          "我 姓 黃 。 佢 返嚟 ， 唔該 你 叫 佢 打電話 畀 我 啦 。",
          "My name is Wong. Please ask him to call me when he gets back.")
    s.say("Ask what his name was, and ask him to speak louder.", "你 叫 咩名 話|waa2 ？ 唔該 大聲 啲 啦 。",
          "What did you say your name was? Please speak louder.")
    s.say("Say Mrs Ho has gone to work.", "何太 返 咗 工 。", "Mrs Ho has gone to work.")
    s.say("Ask when Mr Chan is coming home.", "陳 先生 幾時 返嚟 呀 ？", "When is Mr Chan coming home?")
    s.say("Say you don't know, and ask if there's a message.", "我 唔知 。 有 咩嘢 事 呀 ？",
          "I don't know. Is there a message?")
    s.say("Tell the caller he has the wrong number.", "搭 錯 線 。", "You have the wrong number.")
    s.say("Say: when he comes back, I'll tell him.", "佢 返嚟 ， 我 話 佢 知 啦 。", "When he comes back, I'll tell him.")
    s.character("電話")
    out.append(s)
    return out
