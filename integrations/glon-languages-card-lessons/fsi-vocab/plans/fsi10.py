"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 10: asking the way (pp. 222-240).

A tourist asks a local where the Mandarin Hotel and a department store are.
The grammar is 喺 + place word 'is at', locatives (呢度, 嗰度, 對面, 隔籬,
呢便/嗰便, 左近), place + 有 + noun 'there is…', pivot sentences (對面有個人
打電話), and verb + 到 'manage to' (睇到, 睇唔到). The setting is Hong Kong in
1970 and the place names are FSI's.
Source sections: Basic Conversation, Notes A (restaurants) and B1-6, Drills 1-14,
Say It in Cantonese.
"""
CHAPTER = 10
UNIT = {
    "mainUnitId": "main-1", "number": 10, "title": "FSI 10 — Asking the way",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 10, "sourcePages": "222-240",
    "description": ("Vocabulary-first conversion of FSI Lesson 10: asking where places are, here and there, "
                    "opposite and next door, 'there is…', and 'can you see…?'. Covers the Basic Conversation, "
                    "Notes, Drills 1-14 and Say It in Cantonese."),
}

WORDS = {
    "呢": ("ni1", "this (before a measure word)", "determiner"),
    "遊客": ("jau4 haak3", "tourist", "noun", "FSI yàuhhaak."),
    "邊度": ("bin1 dou6", "where?", "pronoun"),
    "喺": ("hai2", "be at, be in (a place)", "verb"),
    "酒店": ("zau2 dim3", "hotel", "noun"),
    "文華酒店": ("man4 waa4 zau2 dim3", "the Mandarin Hotel (Hong Kong)", "name"),
    "請問": ("ceng2 man6", "may I ask…? excuse me, could you tell me…?", "phrase", "FSI chéng mahn."),
    "本地人": ("bun2 dei6 jan4", "a local; a native of the place", "noun", "FSI búndeihyàhn."),
    "嗰便": ("go2 bin6", "over there; that side", "pronoun"),
    "呢|ne1": ("ne1", "there! (pointing something out)", "interjection",
               "FSI Nē! when pointing. Many speakers say 嗱 naa4 here; tutor to advise."),
    "睇": ("tai2", "look; watch; read", "verb"),
    "到": ("dou2", "verb suffix: manage to (after look: see)", "particle",
          "FSI -dóu, rising tone (dou2); the shared lexicon has 到 dou3 'arrive'."),
    "對面": ("deoi3 min6", "opposite; across the street", "pronoun"),
    "天星碼頭": ("tin1 sing1 maa5 tau4", "the Star Ferry Pier", "name"),
    "公司": ("gung1 si1", "department store; company", "noun"),
    "左近": ("zo2 gan6", "nearby; hereabouts", "pronoun", "FSI jógán (呢左近 'around here')."),
    "間": ("gaan1", "measure word for buildings", "classifier"),
    "銀行": ("ngan4 hong4", "bank", "noun"),
    "隔籬": ("gaak3 lei4", "next door; next to", "pronoun"),
    "呢度": ("ni1 dou6", "here", "pronoun"),
    "嗰度": ("go2 dou6", "there", "pronoun"),
    "餐室": ("caan1 sat1", "Western-style restaurant (café)", "noun", "FSI chāansāt."),
    "茶樓": ("caa4 lau4", "Cantonese teahouse", "noun"),
    "寫字樓": ("se2 zi6 lau4", "office", "noun"),
    "圖書館": ("tou4 syu1 gun2", "library", "noun"),
    "你哋": ("nei5 dei6", "you (plural)", "pronoun"),
    "佢哋": ("keoi5 dei6", "they; them", "pronoun"),
    "我哋": ("ngo5 dei6", "we; us", "pronoun"),
    "大道中": ("daai6 dou6 zung1", "Queen's Road Central", "name", "FSI Daaih Douh Jūng."),
    "中環": ("zung1 waan4", "Central (district of Hong Kong)", "name"),
    "九龍": ("gau2 lung4", "Kowloon", "name"),
    "屋": ("uk1", "house", "noun", "FSI ngūk / ūk: the house, not 'home' (屋企)."),
    "車": ("ce1", "vehicle; car, bus or tram", "noun"),
    "車站": ("ce1 zaam6", "bus or tram stop", "noun"),
    "呢便": ("ni1 bin6", "this side; over here", "pronoun"),
    "邊便": ("bin1 bin6", "which side?", "pronoun"),
    "門口": ("mun4 hau2", "doorway; at the door", "pronoun"),
    "學生": ("hok6 saang1", "student", "noun"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)
SEE = "睇 到|dou2"
NOT_SEE = "睇 唔 到|dou2"


def sessions(c, Session):
    out = []

    # ---- Session 1: where is the Mandarin Hotel? (BC 1-6; Notes B3, B6) ---------------------------
    s = Session(c, 10, 1, "Where is the Mandarin Hotel?",
                "Ask politely where a place is, point it out, and say you can't see it.",
                ["Ask 'could you tell me where … is?'", "Say 'there, over there' and 'I don't see it'."],
                ["請問…喺邊度呀? 'could you tell me where … is?'", "Verb + 到: 睇到 'see', 睇唔到 'can't see'."])
    s.explain("FSI Lesson 10. A tourist in Hong Kong asks a local the way.",
              "Lesson ten. A tourist in Hong Kong asks a local the way.")
    s.explain(*WORDS_FIRST)
    s.word("遊客", "It means a tourist.")
    s.word("邊度", "It means where.")
    s.word("喺", "It means to be at, or in, a place.")
    s.word("酒店", "It means a hotel.")
    s.word("文華酒店", "It is the name of a hotel in Hong Kong: the Mandarin Hotel.")
    s.build("文華酒店 喺 邊度 呀 ？", "Where is the Mandarin Hotel?")
    s.word("請問", "It means: may I ask? Excuse me, could you tell me?")
    s.build("請問 ， 文華酒店 喺 邊度 呀 ？", "Could you please tell me where the Mandarin Hotel is?")
    s.word("本地人", "It means a local person.")
    s.word("嗰便", "It means over there, on that side.")
    s.word("呢|ne1", "Said while pointing, it means: there!", new_meaning=True)
    s.build("呢|ne1 ， 喺 嗰便 。", "There! Over there.")
    s.word("睇", "It means look, or watch, or read.")
    s.word("到|dou2", "After look, it means you manage to: see.")
    s.build("對唔住 ， 我 " + NOT_SEE + " 。", "Excuse me, I don't see it.")
    s.build("嗰便 邊度 呀 ？", "Over there where?")
    s.explain("喺 'be at' needs a place after it: 喺邊度? 'where is it?' 睇 'look' + 到 'manage' = 睇到 'see'; "
              "睇唔到 'look but can't see'.",
              "Be at needs a place after it: be at where? Where is it?",
              "Look, plus the suffix for managing to, means see. With not in the middle: can't see.")
    s.listen("請問 ， 文華酒店 喺 邊度 呀 ？", "Could you please tell me where the Mandarin Hotel is?")
    s.explain(*ROLE)
    s.say("You are the tourist. Ask a local where the Mandarin Hotel is.", "請問 ， 文華酒店 喺 邊度 呀 ？",
          "Could you please tell me where the Mandarin Hotel is?")
    s.say("You are the local. Point: there, over there.", "呢|ne1 ， 喺 嗰便 。", "There! Over there.")
    s.say("As the tourist, say you don't see it, and ask: over there where?", "對唔住 ， 我 " + NOT_SEE + " 。 嗰便 邊度 呀 ？",
          "Excuse me, I don't see it. Over there where?")
    s.character("喺")
    s.character("酒店")
    out.append(s)

    # ---- Session 2: opposite the Star Ferry; next to the bank (BC 7-14; Note B4) -----------------
    s = Session(c, 10, 2, "Next to the bank",
                "Say where something is, ask whether there is one nearby, and say you see it now.",
                ["Say 'opposite the Star Ferry Pier' and 'next to the bank'.", "Ask 'is there a department store near here?'"],
                ["Place + 對面 / 隔籬: 天星碼頭對面 'opposite the Star Ferry'.",
                 "Place + 有 + noun: 嗰便有間 'there's one over there'."])
    s.explain("The tourist also wants a department store.", "The tourist also wants a department store.")
    s.explain(*WORDS_FIRST)
    s.word("對面", "It means opposite, or across the street.")
    s.word("天星碼頭", "It is the Star Ferry Pier, in Hong Kong.")
    s.build("喺 天星碼頭 對面 。", "It's opposite the Star Ferry Pier.")
    s.word("公司", "It means a department store, or a company.")
    s.word("左近", "It means nearby. With this before it: around here.")
    s.build("呢 左近 有 冇 公司 呀 ？", "Is there a department store near here?")
    s.word("間", "It is the measure word for buildings.")
    s.build("有 。 呢|ne1 ， 嗰便 有 間 。", "Yes, there is. There's one over there.")
    s.word("銀行", "It means a bank.")
    s.word("隔籬", "It means next door, or next to.")
    s.build("喺 嗰 間 銀行 隔籬 。", "Next to the bank.")
    s.build("呀 ！ " + SEE + " 嘞 ！ 唔該 。", "Oh, I see it! Thanks.")
    s.explain("A place word can follow another: 天星碼頭對面 'opposite the Star Ferry', 銀行隔籬 'next to the bank'. "
              "Place + 有 + noun means 'there is': 嗰便有間 'there's one over there'.",
              "A place word can follow a noun: the Star Ferry, opposite. The bank, next door.",
              "A place, then have, then a noun, means there is: over there, there is one.")
    s.listen("喺 嗰 間 銀行 隔籬 。", "Next to the bank.")
    s.explain(*ROLE)
    s.say("As the local, say it's opposite the Star Ferry Pier.", "喺 天星碼頭 對面 。", "It's opposite the Star Ferry Pier.")
    s.say("As the tourist, ask if there is a department store near here.", "呢 左近 有 冇 公司 呀 ？",
          "Is there a department store near here?")
    s.say("As the local, say yes: there's one over there, next to the bank.",
          "有 。 呢|ne1 ， 嗰便 有 間 。 喺 嗰 間 銀行 隔籬 。", "Yes. There's one over there, next to the bank.")
    s.say("As the tourist, say: oh, I see it! Thanks.", "呀 ！ " + SEE + " 嘞 ！ 唔該 。", "Oh, I see it! Thanks.")
    s.character("銀行")
    out.append(s)

    # ---- Session 3: here and there (Notes A, B1-B3; Drills 1, 2) ------------------------------------
    s = Session(c, 10, 3, "Here and there",
                "Say where people and things are, and name places around town.",
                ["Say 'I'm here; you're there; where is he?'", "Say someone is at the hotel, the bank or a restaurant."],
                ["呢度 'here', 嗰度 'there', 邊度? 'where?'", "Places: 餐室 (Western), 茶樓 (Cantonese teahouse)."])
    s.explain("Here, there, and places around town.", "Here, there, and places around town.")
    s.explain(*WORDS_FIRST)
    s.word("呢度", "It means here.")
    s.word("嗰度", "It means there.")
    s.build("我 喺 呢度 。", "I'm here.")
    s.build("你 喺 嗰度 。", "You're there.")
    s.build("佢 喺 邊度 呀 ？", "Where is he?")
    s.word("你哋", "It means you, more than one person.")
    s.review("我哋")
    s.word("佢哋", "It means they, or them.")
    s.build("我哋 喺 呢度 ； 你哋 喺 嗰度 ； 佢哋 喺 邊度 呀 ？", "We're here; you're there; where are they?")
    s.word("餐室", "It means a Western style restaurant.")
    s.word("茶樓", "It means a Cantonese teahouse.")
    s.word("寫字樓", "It means an office.")
    s.word("圖書館", "It means a library.")
    s.build("佢 喺 餐室 。", "He's at the restaurant.")
    s.build("佢 喺 茶樓 。", "He's at the teahouse.")
    s.build("佢 喺 寫字樓 。", "He's at the office.")
    s.explain("Restaurants: 餐室 serves Western food; 茶樓 is a Cantonese teahouse, where you choose snacks from trolleys. "
              "喺 + place word: 喺酒店 'at the hotel'. A person or thing needs 呢度 or 嗰度 to become a place: 喺我呢度 'here with me'.",
              "A note on restaurants. One kind serves Western food. The teahouse serves Cantonese snacks from trolleys.",
              "A person becomes a place with here or there after them: here with me.")
    s.build("本 書 喺 我 呢度 。", "The book is here with me.")
    s.listen("佢 喺 邊度 呀 ？", "Where is he?")
    s.explain(*ROLE)
    s.say("Ask where he is.", "佢 喺 邊度 呀 ？", "Where is he?")
    s.say("Say he is at the library.", "佢 喺 圖書館 。", "He's at the library.")
    s.say("Say he is at the bank.", "佢 喺 銀行 。", "He's at the bank.")
    s.say("Say the trousers are here and the shirt is there.", "條 褲 喺 呢度 ； 件 恤衫 喺 嗰度 。",
          "The trousers are here; the shirt is there.")
    s.character("茶樓")
    s.character("書")
    out.append(s)

    # ---- Session 4: not at home; in Central (Drills 3-5, 8) -------------------------------------------
    s = Session(c, 10, 4, "She's not at home",
                "Say where someone is not and where they are, and place streets and districts.",
                ["Say 'Mrs Chan is not at home; she's at the restaurant'.", "Ask 'is Mr Wong at home?'"],
                ["唔喺 'is not at'; 喺唔喺…? 'is … at…?'", "香港呢便 / 九龍嗰便: 'on the Hong Kong side', 'on the Kowloon side'."])
    s.explain("Where people are, and where they are not.", "Where people are, and where they are not.")
    s.explain(*WORDS_FIRST)
    s.review("屋企")
    s.build("陳 太太 唔 喺 屋企 ， 喺 餐室 。", "Mrs Chan is not at home; she's at the restaurant.")
    s.build("黃 先生 喺 唔 喺 屋企 呀 ？", "Is Mr Wong at home?")
    s.word("大道中", "It is Queen's Road Central, a street in Hong Kong.")
    s.build("文華酒店 唔 喺 大道中 ， 喺 天星碼頭 對面 。", "The Mandarin Hotel is not on Queen's Road Central; it's opposite the Star Ferry.")
    s.word("車", "It means a vehicle: a car, bus or tram.")
    s.word("車站", "It means a bus or tram stop.")
    s.word("呢便", "It means this side.")
    s.build("個 車站 唔 喺 對面 ， 喺 呢便 。", "The bus stop is not across the street; it's on this side.")
    s.word("中環", "It is Central, a district of Hong Kong.")
    s.word("九龍", "It is Kowloon, across the harbour from Hong Kong Island.")
    s.word("屋", "It means a house.")
    s.build("佢 間 屋 唔 喺 香港 呢便 ， 喺 九龍 嗰便 。", "His house is not on the Hong Kong side; it's on the Kowloon side.")
    s.explain("屋 is a house as a building; 屋企 is home. People in Hong Kong say 香港呢便 'on the Hong Kong side' "
              "and 九龍嗰便 'on the Kowloon side' of the harbour.",
              "One word means a house as a building. The other means home.",
              "In Hong Kong, people say the Hong Kong side and the Kowloon side of the harbour.")
    s.listen("黃 先生 喺 唔 喺 屋企 呀 ？", "Is Mr Wong at home?")
    s.explain(*ROLE)
    s.say("Say he is not at the library; he is at the department store.", "佢 唔 喺 圖書館 ， 喺 公司 。",
          "He's not at the library; he's at the department store.")
    s.say("Ask if Mr Lee is at the office.", "李 先生 喺 唔 喺 寫字樓 呀 ？", "Is Mr Lee at the office?")
    s.say("Say the bank is in Central.", "間 銀行 喺 中環 。", "The bank is in Central.")
    s.character("屋")
    s.character("車")
    out.append(s)

    # ---- Session 5: next door; at the door (Drills 6, 7, 8, 10) -----------------------------------------
    s = Session(c, 10, 5, "Next door, at the door",
                "Place things relative to each other, and pass on where someone is.",
                ["Say 'the bank is opposite the bus stop' and 'my office is on this side'.",
                 "Say 'Miss Wong told me Miss Lee is at the door'."],
                ["Noun + 對面 / 隔籬 / 呢便.", "邊便? 'which side?'"])
    s.explain("Next door, opposite, and at the door.", "Next door, opposite, and at the door.")
    s.explain(*WORDS_FIRST)
    s.word("門口", "It means the doorway, or at the door.")
    s.word("邊便", "It means which side.")
    s.build("間 銀行 喺 車站 對面 。", "The bank is opposite the bus stop.")
    s.build("間 公司 喺 酒店 對面 。", "The department store is opposite the hotel.")
    s.build("間 公司 喺 餐室 隔籬 。", "The department store is next to the restaurant.")
    s.build("我 嘅 寫字樓 喺 酒店 呢便 。", "My office is on this side, with the hotel.")
    s.build("文華酒店 喺 邊便 呀 ？", "Which side is the Mandarin Hotel on?")
    s.build("黃 小姐 話 我 知 李 小姐 喺 門口 。", "Miss Wong told me Miss Lee is at the door.")
    s.build("你 把 遮 喺 李太 嗰度 。", "Your umbrella is there by Mrs Lee.")
    s.build("枝 原子筆 喺 我 呢度 。", "The ballpoint pen is here with me.")
    s.listen("文華酒店 喺 邊便 呀 ？", "Which side is the Mandarin Hotel on?")
    s.explain(*ROLE)
    s.say("Say the restaurant is next to the library.", "間 餐室 喺 圖書館 隔籬 。", "The restaurant is next to the library.")
    s.say("Say Miss Lee is at the door.", "李 小姐 喺 門口 。", "Miss Lee is at the door.")
    s.say("Say Miss Wong told you Miss Lee is next door.", "黃 小姐 話 我 知 李 小姐 喺 隔籬 。",
          "Miss Wong told me Miss Lee is next door.")
    s.say("Ask which side the Star Ferry Pier is on.", "天星碼頭 喺 邊便 呀 ？", "Which side is the Star Ferry Pier on?")
    s.say("Say it's over there.", "喺 嗰便 。", "It's over there.")
    s.character("門口")
    out.append(s)

    # ---- Session 6: there's one across the street (Notes B4-B6; Drills 9, 11, 13, 14) --------------------
    s = Session(c, 10, 6, "There's one across the street",
                "Say 'there is…' about a place, ask what can be seen, and say who is there doing what.",
                ["Ask 'is there a restaurant around here?' and answer.", "Say 'there's a man at the door looking for you'."],
                ["Place + 有 + noun (+ verb): 門口有個人搵你.", "喺 + place + verb: 佢喺門口等朋友 'he's waiting at the door'."])
    s.explain("There is, there are, and who is doing what where.", "There is, there are, and who is doing what where.")
    s.build("佢 喺 門口 等 朋友 。", "He's waiting at the door for a friend.")
    s.build("佢 喺 銀行 攞 錢 。", "He's at the bank, withdrawing money.")
    s.explain("喺 + place before another verb tells where it happens: 佢喺門口等朋友 'he is waiting at the door for a friend'.",
              "Be at, a place, then another verb, says where it happens: at the door, waiting for a friend.")
    s.build("呢度 左近 有 冇 餐室 呀 ？", "Is there a Western restaurant around here?")
    s.build("有 。 對面 有 間 。", "Yes. There's one across the street.")
    s.build("你 睇 唔 睇 到|dou2 對面 有 咩嘢 呀 ？", "Can you see what there is opposite us?")
    s.build("對面 有 間 酒店 。", "There's a hotel across the street.")
    s.build("門口 嗰度 有 個 人 搵 你 。", "There's a man at the door looking for you.")
    s.build("寫字樓 嗰度 有 個 美國 人 睇 書 。", "In the office over there an American is reading.")
    s.explain("嗰個人喺門口 'that man is at the door' is about a known person. 門口有個人… 'there's someone at the door…' "
              "introduces someone new.",
              "That man is at the door: a person you know. At the door there is a man: someone new.")
    s.listen("有 。 對面 有 間 。", "Yes. There's one across the street.")
    s.explain(*ROLE)
    s.say("Ask if there is a bank around here.", "呢度 左近 有 冇 銀行 呀 ？", "Is there a bank around here?")
    s.say("Say yes, there's one next door.", "有 。 隔籬 有 間 。", "Yes. There's one next door.")
    s.say("Say there's someone over there making a phone call.", "嗰便 有 個 人 打電話 。",
          "Over there, someone is making a phone call.")
    s.say("Ask if he can see what is next door.", "你 睇 唔 睇 到|dou2 隔籬 有 咩嘢 呀 ？", "Can you see what there is next door?")
    s.character("對面")
    out.append(s)

    # ---- Session 7: Say It in Cantonese --------------------------------------------------------------
    s = Session(c, 10, 7, "Finding your way",
                "Ask the way and answer, and talk about where people and things are.",
                ["Ask a passer-by for places in town.", "Answer a friend's questions about where things are."],
                ["請問…喺邊度呀?", "Place + 有 + noun."])
    s.explain("Say it in Cantonese (FSI section V). First you ask a passer-by; then a friend.",
              "Say it in Cantonese. First you ask a passer by. Then you ask a friend.")
    s.word("學生", "It means a student.")
    s.say("Ask a passer-by where the Star Ferry is.", "請問 ， 天星碼頭 喺 邊度 呀 ？",
          "Could you please tell me where the Star Ferry is?")
    s.say("He points: there, over there.", "呢|ne1 ， 喺 嗰便 。", "There! It's over there.")
    s.say("Ask if there is a bus stop around here.", "呢 左近 有 冇 車站 呀 ？", "Is there a bus stop around here?")
    s.say("He says yes, there's one opposite the library.", "有 。 圖書館 對面 有 個 。",
          "Yes, there's one opposite the library.")
    s.say("Ask a friend where her umbrella is.", "你 把 遮 喺 邊度 呀 ？", "Where is your umbrella?")
    s.say("She says it's here.", "喺 呢度 。", "It's here.")
    s.say("Ask if she can see what is across the street.", "你 睇 唔 睇 到|dou2 對面 有 咩嘢 呀 ？",
          "Can you see what's across the street?")
    s.say("She says there's a teahouse across the street.", "對面 有 間 茶樓 。", "Across the street there's a teahouse.")
    s.say("Ask if Mr Wong is in his office now.", "黃 先生 而家 喺 唔 喺 寫字樓 呀 ？", "Is Mr Wong in his office now?")
    s.say("She says no, he's at home.", "唔 喺 ， 佢 喺 屋企 。", "No, he's at home.")
    s.say("Say there's a man over there making a phone call: does she know him?",
          "嗰便 有 個 人 打電話 ， 你 識 唔 識 佢 呀 ？", "There's a man over there making a phone call. Do you know him?")
    s.say("She says yes, he's her student.", "識 ， 佢 係 我 學生 。", "Yes, he's my student.")
    s.character("學生")
    out.append(s)
    return out
