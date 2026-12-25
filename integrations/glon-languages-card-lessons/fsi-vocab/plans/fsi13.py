"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 13: directing a taxi (pp. 289-308).

A passenger who has forgotten the street name directs a taxi driver: straight on,
right, left, a little farther, stop, turn in, park. The grammar is 叫做 'is
called', 一直 'straight', 就 'then; right away', 可以 'may; can (be willing)',
place + 停/泊 either side of the verb, 過 'pass', 啦 for friendly advice, and
verb + adjective + 啲 'more…' (揸快啲).
Source sections: Basic Conversation, Notes 1-6, Drills 1-17, Say It in Cantonese.
"""
CHAPTER = 13
UNIT = {
    "mainUnitId": "main-1", "number": 13, "title": "FSI 13 — Directing a taxi",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 13, "sourcePages": "289-308",
    "description": ("Vocabulary-first conversion of FSI Lesson 13: giving directions to a driver, asking what "
                    "something is called, saying what is and isn't allowed, and asking for faster, slower or "
                    "cheaper. Covers the Basic Conversation, Notes, Drills 1-17 and Say It in Cantonese."),
}

WORDS = {
    "搭客": ("daap3 haak3", "passenger", "noun"),
    "條": ("tiu4", "measure word for streets, roads and long things", "classifier"),
    "名": ("meng2", "name", "noun"),
    "叫做": ("giu3 zou6", "be called; be named", "verb"),
    "一直": ("jat1 zik6", "straight (on)", "adverb"),
    "行": ("haang4", "go; walk; drive", "verb"),
    "到": ("dou3", "arrive; get to", "verb"),
    "話": ("waa6", "say; tell", "verb"),
    "轉右": ("zyun2 jau6", "turn right", "verb",
            "FSI jyun yauh (zyun3); the shared lexicon's recording is zyun2. Tutor to confirm the tone."),
    "轉左": ("zyun2 zo2", "turn left", "verb", "As 轉右: FSI jyun jó."),
    "轉": ("zyun3", "turn", "verb"),
    "過啲": ("gwo3 di1", "a little farther on; beyond", "phrase", "FSI gwodī."),
    "添": ("tim1", "particle: still more; in addition", "particle"),
    "過": ("gwo3", "pass; go past", "verb"),
    "就": ("zau6", "then; right away", "adverb"),
    "左手便": ("zo2 sau2 bin6", "left-hand side; on the left", "pronoun", "FSI jósáubihn."),
    "右手便": ("jau6 sau2 bin6", "right-hand side; on the right", "pronoun"),
    "停": ("ting4", "stop", "verb"),
    "停車": ("ting4 ce1", "stop the car", "verb"),
    "可以": ("ho2 ji5", "may; can (be allowed to; be willing to)", "verb"),
    "可": ("ho2", "may (first syllable of may, repeated in questions: may or may not?)", "verb"),
    "借": ("ze3", "lend; borrow", "verb"),
    "入": ("jap6", "go in; enter", "verb"),
    "入去": ("jap6 heoi3", "go in", "verb"),
    "位": ("wai2", "place; space; seat", "noun"),
    "泊車": ("paak3 ce1", "park a car", "verb"),
    "入便": ("jap6 bin6", "inside", "pronoun"),
    "等陣": ("dang2 zan6", "wait a moment", "verb"),
    "番轉頭": ("faan1 zyun3 tau4", "turn around and go back", "verb", "FSI fàanjyuntàuh."),
    "褪後": ("tan3 hau6", "back up; reverse (a car)", "verb", "FSI tanhauh. Character as commonly written; tutor to confirm."),
    "掉頭": ("diu6 tau4", "turn (a car) around", "verb", "FSI diuhtàuh."),
    "永安公司": ("wing5 on1 gung1 si1", "Wing On (a Hong Kong department store)", "name"),
    "英文": ("jing1 man2", "English (language)", "noun"),
    "揸車": ("zaa1 ce1", "drive a car", "verb"),
    "揸": ("zaa1", "drive (a vehicle); hold", "verb"),
    "國": ("gwok3", "country", "noun"),
    "教": ("gaau3", "teach", "verb"),
    "快啲": ("faai3 di1", "faster; a bit quicker", "phrase"),
    "慢啲": ("maan6 di1", "slower; a bit slower", "phrase"),
    "的士": ("dik1 si2", "taxi", "noun"),
    "中國": ("zung1 gwok3", "China", "name"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: where to? (BC 1-7; Note 1) ---------------------------------------------------------
    s = Session(c, 13, 1, "Where to?",
                "Tell a taxi driver you don't remember the street name, and to go straight on for now.",
                ["Say 'I don't remember the name of that street'.", "Say 'go straight first; I'll tell you as we go along'."],
                ["條街叫做咩名呀? 'what is the street called?'", "一直行 'go straight on'."])
    s.explain("FSI Lesson 13. A passenger takes a taxi.", "Lesson thirteen. A passenger takes a taxi.")
    s.explain(*WORDS_FIRST)
    s.build("去 邊度 呀 ？", "Where to?")
    s.word("搭客", "It means a passenger.")
    s.review("街")
    s.review("條")
    s.word("名", "It means a name.")
    s.word("叫做", "It means: is called.")
    s.build("嗰 條 街 叫做 咩名 呀 ？", "What's the name of that street?")
    s.build("我 唔記得 嗰 條 街 叫做 咩名 。", "I don't remember the name of the street.")
    s.word("一直", "It means straight on.")
    s.word("行", "It means go, walk, or drive.")
    s.build("你 一直 行 先 。", "Go straight first.")
    s.word("到", "It means arrive, or get to.")
    s.build("到 咁上下 ， 我 話 你 聽 。", "I'll tell you as we go along.")
    s.explain("一直行 'go straight on'; 先 at the end: for now, before anything else. 話你聽 'tell you' is literally "
              "'say for you to hear'.",
              "Straight, go, first: go straight on for now.",
              "Say, you, hear: I will tell you.")
    s.listen("你 一直 行 先 。", "Go straight first.")
    s.explain(*ROLE)
    s.say("You are the driver. Ask where to.", "去 邊度 呀 ？", "Where to?")
    s.say("You are the passenger. Say you don't remember the name of the street.",
          "我 唔記得 嗰 條 街 叫做 咩名 。", "I don't remember the name of the street.")
    s.say("Tell him to go straight first, and you'll tell him as you go along.",
          "你 一直 行 先 。 到 咁上下 ， 我 話 你 聽 。", "Go straight first. I'll tell you as we go along.")
    s.character("名")
    s.character("行")
    out.append(s)

    # ---- Session 2: turn right here (BC 8-14; Notes 2, 6) -----------------------------------------------
    s = Session(c, 13, 2, "Turn right here",
                "Tell the driver to turn right or left, go a little farther, and say you've arrived.",
                ["Say 'turn right here' and 'a little farther on, turn left'.", "Say 'pass a few buildings and that's it'."],
                ["轉右, 轉左; 過啲 'a little farther'.", "A, 就 B: 'A, then B'."])
    s.explain("The passenger directs the taxi.", "The passenger directs the taxi.")
    s.explain(*WORDS_FIRST)
    s.word("轉右", "It means turn right.")
    s.build("喺 呢度 轉右 。", "Turn right here.")
    s.word("轉左", "It means turn left.")
    s.word("過啲", "It means a little farther on.")
    s.build("過啲 ， 轉左 。", "Just a little farther on, turn left.")
    s.build("係 唔 係 呢度 呀 ？", "Is this the place?")
    s.word("添", "At the end it can mean: still more.", new_meaning=True)
    s.build("唔 係 ， 過啲 添 。", "No, still farther.")
    s.word("過", "It means pass, or go past.")
    s.word("就", "It means then, or right away.")
    s.build("過 幾 間 ， 就 係 嘞 。", "Pass a few buildings more and that's it.")
    s.build("到 嘞 ！", "Here it is!")
    s.word("左手便", "It means the left hand side.")
    s.build("喺 左手便 嗰 間 。", "It's that building on the left.")
    s.explain("A, 就 B: 'when A, then B': 過幾間, 就係嘞 'pass a few buildings, then that's it'. 就 comes after the subject "
              "of the second part and right before its verb.",
              "A, then B: pass a few buildings, then that's it.",
              "Then comes right before the verb of the second part.")
    s.listen("過啲 ， 轉左 。", "Just a little farther on, turn left.")
    s.explain(*ROLE)
    s.say("As the passenger, say: turn right here.", "喺 呢度 轉右 。", "Turn right here.")
    s.say("Say: a little farther on, turn left.", "過啲 ， 轉左 。", "Just a little farther on, turn left.")
    s.say("As the driver, ask: is this the place?", "係 唔 係 呢度 呀 ？", "Is this the place?")
    s.say("As the passenger, say no, still farther: pass a few buildings and that's it.",
          "唔 係 ， 過啲 添 。 過 幾 間 ， 就 係 嘞 。", "No, still farther. Pass a few buildings more and that's it.")
    s.say("Say: here it is! It's the building on the left.", "到 嘞 ！ 喺 左手便 嗰 間 。", "Here it is! It's that building on the left.")
    s.character("轉右")
    s.character("轉左")
    out.append(s)

    # ---- Session 3: you can't stop here (BC 15-22; Notes 3a, 4) -----------------------------------------
    s = Session(c, 13, 3, "You can't stop here",
                "Say stopping isn't allowed, direct the driver into a driveway, and ask him to wait.",
                ["Say 'you can't stop here; turn in'.", "Say 'inside there's a place to park' and 'I'll be right back'."],
                ["唔可以 + verb: not allowed to.", "有位泊車 'there's a place to park'; 我就返嚟 'I'll be right back'."])
    s.explain("The driver can't stop outside the building.", "The driver can't stop outside the building.")
    s.explain(*WORDS_FIRST)
    s.word("停", "It means stop.")
    s.word("停車", "It means stop the car.")
    s.word("可以", "It means may, or can: be allowed to.")
    s.build("呢度 唔 可以 停車 。", "You can't stop here.")
    s.word("入", "It means go in.")
    s.word("入去", "It means go in, there.")
    s.word("轉", "It means turn.")
    s.build("轉 入去 啦 。", "Turn in.")
    s.word("位", "It means a place, a space, or a seat.", new_meaning=True)
    s.word("泊車", "It means park a car.")
    s.word("入便", "It means inside.")
    s.build("入便 有 位 泊車 。", "Inside there's a place to park.")
    s.build("好 嘞 。 喺 呢度 停車 啦 。", "OK, stop here.")
    s.word("等陣", "It means wait a moment.")
    s.build("唔該 你 等陣 ， 我 就 返嚟 。", "Please wait: I'll be right back.")
    s.explain("可以 'may, be allowed to': 呢度唔可以停車 'you can't stop here'. With stopping and parking, the place can go first "
              "or after: 喺呢度停車 or 停喺呢度. 就 before a verb: right away.",
              "May, be allowed to: here, not allowed to stop.",
              "With stopping and parking, the place can come before or after the verb.")
    s.listen("呢度 唔 可以 停車 。", "You can't stop here.")
    s.explain(*ROLE)
    s.say("As the driver, say he can't stop here.", "呢度 唔 可以 停車 。", "You can't stop here.")
    s.say("As the passenger, point to the driveway: turn in; inside there's a place to park.",
          "轉 入去 啦 。 入便 有 位 泊車 。", "Turn in. Inside there's a place to park.")
    s.say("Say: OK, stop here. Please wait, I'll be right back.", "好 嘞 。 喺 呢度 停車 啦 。 唔該 你 等陣 ， 我 就 返嚟 。",
          "OK, stop here. Please wait, I'll be right back.")
    s.character("停")
    s.character("入")
    out.append(s)

    # ---- Session 4: may I? (Notes 2, 3; Drills 1, 2, 4-6, 10) ------------------------------------------
    s = Session(c, 13, 4, "May I turn here?",
                "Ask whether something is allowed, say what isn't, and ask someone to do you a favour.",
                ["Ask 'may I stop here?' and 'is it OK to turn right here?'", "Say 'I can lend you a hundred dollars'."],
                ["可唔可以…呀? 'may I…?'", "可以 also means 'able and willing': 我可以借一百蚊畀你."])
    s.explain("Is it allowed? Can you do me a favour?", "Is it allowed? Can you do me a favour?")
    s.explain(*WORDS_FIRST)
    s.word("可", "In a question, may is said: may, not, may.")
    s.build("可 唔 可以 喺 呢度 停車 呀 ？", "May I stop here?")
    s.build("呢度 唔 可以 轉右 。", "It's not allowed to turn right here.")
    s.word("番轉頭", "It means turn around and go back.")
    s.build("可以 喺 呢度 番轉頭 。", "You may turn around and go back here.")
    s.word("掉頭", "It means turn a car around.")
    s.build("呢度 唔 可以 掉頭 。", "You can't turn around here.")
    s.word("褪後", "It means back up, or reverse.")
    s.build("褪後 啦 ， 嗰度 後便 有 個 位 泊車 。", "Back up: behind us there's a place to park.")
    s.build("好 唔 好 喺 呢度 轉右 呀 ？", "Is it OK to turn right here?")
    s.word("借", "It means lend, or borrow.")
    s.build("我 可以 借 一 百 蚊 畀 你 。", "I can lend you a hundred dollars.")
    s.build("對唔住 ， 我 唔 可以 嚟 接 你 ， 我 有 啲 事 。", "I'm sorry, I can't come to get you; I have something to attend to.")
    s.build("過 兩 個 車站 ， 就 係 嘞 。", "Pass two bus stops, and there you are.")
    s.explain("可以 has two meanings: 'be allowed to' (呢度唔可以泊車) and 'be willing and able to' (我可以借錢畀你). "
              "番轉頭 is for when you have gone too far and want to go back the other way.",
              "May has two meanings: be allowed to, and be willing and able to.",
              "Turn around and go back: for when you have gone too far.")
    s.listen("可 唔 可以 喺 呢度 停車 呀 ？", "May I stop here?")
    s.explain(*ROLE)
    s.say("Ask if you may park here.", "可 唔 可以 喺 呢度 泊車 呀 ？", "May I park here?")
    s.say("Say it's not allowed to turn left here.", "呢度 唔 可以 轉左 。", "You can't turn left here.")
    s.say("Say: pass one street, and there you are.", "過 一 條 街 ， 就 係 嘞 。", "Pass one street, and there you are.")
    s.say("Ask if he can lend you a hundred dollars.", "你 可 唔 可以 借 一 百 蚊 畀 我 呀 ？", "Can you lend me a hundred dollars?")
    s.character("可以")
    out.append(s)

    # ---- Session 5: stop at Wing On; what is it called? (Drills 2, 3, 7-9, 11, 13, 14) ---------------------
    s = Session(c, 13, 5, "Stop at Wing On",
                "Say where to stop, ask what something is called, and ask how to say a word in English.",
                ["Say 'please stop a little beyond Wing On'.", "Ask 'what's that store called?' and 'how do you say shoes in English?'"],
                ["喺 + place + 停車; 停喺 + place.", "…英文叫做咩嘢呀? 'what is … in English?'"])
    s.explain("Where to stop, and what things are called.", "Where to stop, and what things are called.")
    s.explain(*WORDS_FIRST)
    s.word("永安公司", "It is Wing On, a department store in Hong Kong.")
    s.build("唔該 你 喺 永安公司 停車 啦 。", "Please stop the car at Wing On.")
    s.build("唔該 你 喺 永安公司 過啲 停車 啦 。", "Please stop a little beyond Wing On.")
    s.build("停 喺 邊度 呀 ？", "Where should I stop?")
    s.build("停 喺 天星碼頭 啦 。", "Stop at the Star Ferry.")
    s.build("嗰 間 公司 叫做 咩名 呀 ？", "What's the name of that department store?")
    s.build("叫做 永安公司 。", "It's called the Wing On Company.")
    s.build("對唔住 ， 我 唔知 叫做 咩名 。", "Excuse me, I don't know what it's called.")
    s.review("英文")
    s.build("鞋 ， 英文 叫做 咩嘢 呀 ？", "How do you say 'shoes' in English?")
    s.word("右手便", "It means the right hand side.")
    s.build("唔該 你 轉 入 右手便 啦 。", "Please turn in on the right hand side.")
    s.build("永安公司 過啲 轉左 ， 唔 係 轉右 。", "Turn left a little beyond Wing On, not right.")
    s.build("佢 喺 隔籬 嗰 間 。", "He's in the one next door.")
    s.listen("嗰 間 公司 叫做 咩名 呀 ？", "What's the name of that department store?")
    s.explain(*ROLE)
    s.say("Ask what the teahouse next door is called.", "隔籬 間 茶樓 叫做 咩名 呀 ？", "What's the name of the teahouse next door?")
    s.say("Ask how you say 'apple' in English.", "蘋果 ， 英文 叫做 咩嘢 呀 ？", "How do you say 'apple' in English?")
    s.say("Tell the driver to stop at the Mandarin Hotel.", "停 喺 文華酒店 啦 。", "Stop at the Mandarin Hotel.")
    s.say("Ask if there's a place to park in front.", "前便 有 冇 位 泊車 呀 ？", "Is there a place to park in front?")
    s.character("英文")
    out.append(s)

    # ---- Session 6: faster, please (Notes 5; Drills 12, 15-17) -------------------------------------------
    s = Session(c, 13, 6, "Faster, please",
                "Talk about driving, ask someone to go faster or slower, and give friendly advice.",
                ["Ask 'can you drive?' and 'who taught you to drive?'", "Say 'please drive faster' and 'sell it cheaper'."],
                ["Verb + 快啲 / 慢啲 / 平啲: more…", "唔好…啦 (mid tone): friendly advice."])
    s.explain("Driving, and asking for more or less.", "Driving, and asking for more or less.")
    s.explain(*WORDS_FIRST)
    s.word("揸車", "It means drive a car.")
    s.build("你 識 唔 識 揸車 㗎 ？", "Do you know how to drive?")
    s.build("我 唔 識 揸車 。", "I don't know how to drive.")
    s.word("教", "It means teach.")
    s.build("邊個 教 你 揸車 㗎 ？", "Who taught you to drive?")
    s.build("你 喺 邊度 學 揸車 㗎 ？", "Where did you learn to drive?")
    s.word("揸", "It means drive, or hold.")
    s.word("快啲", "It means faster.")
    s.word("慢啲", "It means slower.")
    s.build("唔該 你 揸 快啲 啦 ！", "Please drive faster!")
    s.build("唔該 你 講 慢啲 啦 ！", "Please speak more slowly!")
    s.build("唔該 你 賣 平 啲 啦 ！", "Sell it cheaper!")
    s.build("唔好 食 煙 啦 。", "Better not smoke.")
    s.explain("Verb + adjective + 啲 asks for 'more': 揸快啲 'drive faster', 講慢啲 'speak slower', 賣平啲 'sell cheaper'. "
              "唔好…啦, with 啦 said at mid pitch, is friendly advice rather than an order.",
              "A verb, an adjective, and a bit, asks for more: drive faster, speak slower, sell cheaper.",
              "Don't, with a mid pitch ending, is friendly advice rather than an order.")
    s.word("的士", "It means a taxi.")
    s.word("國", "It means a country.")
    s.build("你 鍾意 揸 邊 國 嘅 車 呀 ？", "Which country's cars do you like to drive?")
    s.word("中國", "It means China.")
    s.listen("唔該 你 揸 快啲 啦 ！", "Please drive faster!")
    s.explain(*ROLE)
    s.say("Ask if he knows how to drive.", "你 識 唔 識 揸車 㗎 ？", "Do you know how to drive?")
    s.say("Ask the tailor to make it a bit longer.", "唔該 你 做 長 啲 啦 ！", "Make it a bit longer, please!")
    s.say("Ask the taxi driver to go slower.", "唔該 你 揸 慢啲 啦 ！", "Please drive slower!")
    s.say("Advise him not to turn around here.", "唔好 喺 呢度 番轉頭 啦 。", "Better not turn around here.")
    s.character("快啲")
    s.character("教")
    out.append(s)

    # ---- Session 7: Say It in Cantonese ------------------------------------------------------------------
    s = Session(c, 13, 7, "Giving directions",
                "Ask what places are called and direct a driver from start to finish.",
                ["Ask which building is Wing On, and what a street is called.", "Direct a driver and say where to stop."],
                ["叫做…", "可以 / 唔可以; 過啲; 轉右, 轉左."])
    s.explain("Say it in Cantonese (FSI section V). You speak to a classmate.",
              "Say it in Cantonese. You speak to a classmate, and they respond.")
    s.say("Ask which building is the Wing On Company.", "請問 ， 邊 間 係 永安公司 呀 ？",
          "Could you please tell me which building is the Wing On Company?")
    s.say("They say it's the one on the right hand side.", "右手便 嗰 間 。", "It's that one on the right hand side.")
    s.say("Ask the name of this street.", "呢 條 街 叫做 咩名 呀 ？", "What's the name of this street?")
    s.say("They say it is Queen's Road Central.", "呢 條 係 大道中 。", "This is Queen's Road Central.")
    s.say("Ask if this is Nathan Road.", "呢 條 係 唔 係 彌敦道 呀 ？", "Is this Nathan Road?")
    s.say("They say no: Nathan Road is on the Kowloon side.", "唔 係 ， 彌敦道 喺 九龍 嗰便 。",
          "No: Nathan Road is on the Kowloon side.")
    s.say("Say: here it is! Please stop here.", "到 嘞 ！ 唔該 你 喺 呢度 停車 啦 。", "Here it is! Please stop here.")
    s.say("The driver says you can't stop here: a little farther on it's OK.", "呢度 唔 可以 停車 ， 過啲 就 可以 。",
          "It's not permitted to stop here; a little farther on it's OK.")
    s.say("Ask if it's OK to park here.", "呢度 可 唔 可以 泊車 呀 ？", "Is it OK to park here?")
    s.say("They say no: turn in there to the right; there's a place inside.", "唔 可以 。 轉 入 右手便 啦 ， 入便 有 位 。",
          "No. Go in there to the right: there's a place inside.")
    s.say("Ask if they can drive.", "你 識 唔 識 揸車 㗎 ？", "Can you drive a car?")
    s.say("Tell the driver to turn right just beyond the library.", "圖書館 過啲 轉右 。", "Turn right just beyond the library.")
    s.character("的士")
    out.append(s)
    return out
