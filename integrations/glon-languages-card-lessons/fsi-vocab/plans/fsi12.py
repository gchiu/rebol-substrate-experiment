"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 12: at the bus stop (pp. 265-288).

Mrs Chan and Mrs Wong meet at a bus stop: where are you going, and why? The
grammar is the multi-verb sentence (去銀行攞錢, 接我個女去睇醫生), 喺…住,
co-verbs 同 'with', 跟 'follow' and 送 'take someone to', family words and how
they take a possessor (我媽媽 but 我個女), 前便/後便, and answering a
negative question (你冇電話啊? 係呀, 冇).
Source sections: Basic Conversation, Notes A1-2 and B1-13, Drills 1-15, Say It in Cantonese.
"""
CHAPTER = 12
UNIT = {
    "mainUnitId": "main-1", "number": 12, "title": "FSI 12 — Where are you going?",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 12, "sourcePages": "265-288",
    "description": ("Vocabulary-first conversion of FSI Lesson 12: greetings at the bus stop, going somewhere to do "
                    "something, family members, where people live and work, following and taking people, and "
                    "answering negative questions. Covers the Basic Conversation, Notes, Drills 1-15 and Say It "
                    "in Cantonese."),
}

WORDS = {
    "去": ("heoi3", "go", "verb"),
    "學校": ("hok6 haau6", "school", "noun"),
    "女|neoi2": ("neoi2", "daughter", "noun",
                "FSI néui (rising tone) for 'daughter'; the shared lexicon has 女 neoi5 'female'."),
    "接": ("zip3", "meet, fetch, pick up (a person)", "verb"),
    "媽媽": ("maa4 maa1", "mother", "noun"),
    "探": ("taam3", "visit (a person)", "verb"),
    "住": ("zyu6", "live (somewhere)", "verb"),
    "架": ("gaa3", "measure word for vehicles", "classifier"),
    "號": ("hou6", "number (of a bus, a house)", "noun"),
    "後便": ("hau6 bin6", "behind; at the back", "pronoun"),
    "冇錯": ("mou5 co3", "that's right; correct", "phrase"),
    "跟住": ("gan1 zyu6", "follow; come behind", "verb"),
    "仔": ("zai2", "son", "noun"),
    "仔女": ("zai2 neoi5", "children (sons and daughters)", "noun",
            "FSI jáinéui (rising néui); this course follows the shared lexicon's zai2 neoi5. Tutor to confirm."),
    "先生": ("sin1 saang1", "husband (also Mr; teacher)", "noun"),
    "太太": ("taai3 taai2", "wife; married woman", "noun"),
    "爸爸": ("baa4 baa1", "father", "noun"),
    "女朋友": ("neoi5 pang4 jau5", "girlfriend", "noun"),
    "男朋友": ("naam4 pang4 jau5", "boyfriend", "noun"),
    "家姐": ("gaa1 ze1", "elder sister", "noun"),
    "細佬": ("sai3 lou2", "younger brother", "noun"),
    "做": ("zou6", "do; work; make", "verb"),
    "醫生": ("ji1 sang1", "doctor", "noun"),
    "睇醫生": ("tai2 ji1 sang1", "see a doctor", "verb"),
    "嘢": ("je5", "things; stuff", "noun"),
    "買嘢": ("maai5 je5", "go shopping; buy things", "verb"),
    "做事": ("zou6 si6", "work; have a job", "verb"),
    "彌敦道": ("nei4 deon1 dou6", "Nathan Road (Kowloon)", "name"),
    "樓|lau2": ("lau2", "floor, storey (of a building)", "classifier",
               "FSI láu: 三樓 'third floor'. The shared lexicon has 樓 lau4 'building'."),
    "跟": ("gan1", "follow (before another verb)", "verb"),
    "送": ("sung3", "take (someone) to a place and leave them; deliver", "verb"),
    "唔好": ("m4 hou2", "don't (do it)", "adverb"),
    "度": ("dou6", "place (after a person: at someone's place)", "noun", "FSI douh, the place-word ending."),
    "前便": ("cin4 bin6", "in front; the front", "pronoun"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: where are you going? (BC 1-6; Culture note 1; Note B2) ------------------------------
    s = Session(c, 12, 1, "Where are you going?",
                "Greet a friend by asking where she's going, and say where you're going and why.",
                ["Ask 'where are you going?' and say 'I'm going to the bank to get some money'.",
                 "Ask 'what are you going there for?'"],
                ["去 + place + what you will do there: 去銀行攞錢.", "去邊度呀? is a greeting, like 'how are you?'"])
    s.explain("FSI Lesson 12. Two friends meet at the bus stop.", "Lesson twelve. Two friends meet at the bus stop.")
    s.explain(*WORDS_FIRST)
    s.review("去")
    s.build("呀 ， 黃 太太 ， 去 邊度 呀 ？", "Ah, Mrs Wong, where are you going?")
    s.build("我 去 銀行 攞 錢 。 你 呢 ？", "I'm going to the bank to get some money. And you?")
    s.word("學校", "It means a school.")
    s.build("我 去 學校 。", "I'm going to school.")
    s.build("去 嗰度 有 咩嘢 事 呀 ？", "What is it you're going there for?")
    s.explain("A Cantonese sentence can string verbs together: 去銀行攞錢 'go to the bank, get money'. "
              "去邊度呀? 'where are you going?' is an everyday greeting, not nosiness: you can just answer 出街 'going out'.",
              "Cantonese strings verbs together: go to the bank, get money.",
              "Where are you going is an everyday greeting. You can simply answer: going out.")
    s.build("返工 呀 ？", "Going to work?")
    s.build("食 咗 飯 未 呀 ？", "Have you eaten yet?")
    s.build("未 呀 ， 你 呢 ？", "Not yet, and you?")
    s.listen("我 去 銀行 攞 錢 。 你 呢 ？", "I'm going to the bank to get some money. And you?")
    s.explain(*ROLE)
    s.say("You are Mrs Chan. Greet Mrs Wong: where is she going?", "呀 ， 黃 太太 ， 去 邊度 呀 ？",
          "Ah, Mrs Wong, where are you going?")
    s.say("You are Mrs Wong. Say you're going to the bank to get money, and ask her.", "我 去 銀行 攞 錢 。 你 呢 ？",
          "I'm going to the bank to get some money. And you?")
    s.say("As Mrs Chan, say you're going to the school.", "我 去 學校 。", "I'm going to school.")
    s.say("As Mrs Wong, ask what she's going there for.", "去 嗰度 有 咩嘢 事 呀 ？", "What is it you're going there for?")
    s.character("去")
    s.character("學校")
    out.append(s)

    # ---- Session 2: fetching my daughter (BC 7-12; Notes 9, 10, 11) --------------------------------------
    s = Session(c, 12, 2, "Fetching my daughter",
                "Say you're picking someone up and taking them to visit someone, and say where people live.",
                ["Say 'I'm going to get my daughter; I'm taking her to visit my mother'.", "Ask 'where does your mother live?'"],
                ["接 'fetch a person'; 帶 'take along'; 探 'visit'.", "喺 + place + 住 'live in'."])
    s.explain("Mrs Chan explains why she is going to the school.", "Mrs Chan explains why she is going to the school.")
    s.explain(*WORDS_FIRST)
    s.word("女|neoi2", "It means daughter.")
    s.word("接", "It means meet, fetch, or pick up a person.")
    s.build("我 去 接 我 個 女|neoi2 。", "I'm going to get my daughter.")
    s.build("佢 而家 喺 學校 等 我 。", "She's at school now, waiting for me.")
    s.word("媽媽", "It means mother.")
    s.word("探", "It means visit a person.")
    s.build("我 帶 佢 去 探 我 媽媽 。", "I'm taking her to visit my mother.")
    s.word("住", "It means live, somewhere.")
    s.build("你 媽媽 喺 邊度 住 呀 ？", "Where does your mother live?")
    s.build("佢 喺 九龍 住 。", "She lives in Kowloon.")
    s.explain("喺 + place goes before most verbs: 佢喺學校等我 'she's at school waiting for me'. With 住 'live' it can go "
              "before or after: 佢喺九龍住 or 佢住喺九龍.",
              "Be at, and a place, goes before most verbs: at school, waiting for me.",
              "With live, it can go before or after: in Kowloon, live. Or: live in Kowloon.")
    s.build("佢 住 喺 九龍 。", "She lives in Kowloon.")
    s.listen("你 媽媽 喺 邊度 住 呀 ？", "Where does your mother live?")
    s.explain(*ROLE)
    s.say("As Mrs Chan, say you're going to get your daughter: she's at school waiting for you.",
          "我 去 接 我 個 女|neoi2 。 佢 而家 喺 學校 等 我 。", "I'm going to get my daughter. She's at school now, waiting for me.")
    s.say("Say you're taking her to visit your mother.", "我 帶 佢 去 探 我 媽媽 。", "I'm taking her to visit my mother.")
    s.say("As Mrs Wong, ask where her mother lives.", "你 媽媽 喺 邊度 住 呀 ？", "Where does your mother live?")
    s.say("As Mrs Chan, say she lives in Kowloon.", "佢 喺 九龍 住 。", "She lives in Kowloon.")
    s.character("接")
    s.character("住")
    out.append(s)

    # ---- Session 3: is it a Number 8? (BC 13-20; Note 7) ------------------------------------------------
    s = Session(c, 12, 3, "Is it a Number 8?",
                "Say a bus is coming, ask its number, and say what is behind it.",
                ["Say 'there's a bus coming; is it a Number 8?'", "Say 'there's a Number 8 behind it'."],
                ["架 for vehicles: 架車; 八號 'Number 8'.", "後便 'behind'; 跟住 'following'."])
    s.explain("Mrs Wong looks down the street and sees a bus coming.",
              "Mrs Wong looks down the street and sees a bus coming.")
    s.explain(*WORDS_FIRST)
    s.review("嚟")
    s.word("架", "It is the measure word for vehicles.")
    s.build("呀 ， 有 架 車 嚟 嘞 。", "Oh, there's a bus coming.")
    s.word("號", "It means number: of a bus, or a house.", new_meaning=True)
    s.build("係 唔 係 八 號 呀 ？", "Is it a Number 8?")
    s.review("清楚")
    s.build("我 睇 唔 清楚 。", "I can't see clearly.")
    s.build("唔 係 八 號 ， 係 三 號 。", "It's not a Number 8, it's a Number 3.")
    s.word("後便", "It means behind, or at the back.")
    s.build("後便 有 架 八 號 。", "There's a Number 8 behind it.")
    s.word("冇錯", "It means: that's right.")
    s.word("跟住", "It means following, or coming behind.")
    s.build("冇錯 ， 三 號 後便 跟住 有 架 八 號 。", "That's right: behind the Number 3, there's a Number 8 following.")
    s.explain("架 is the measure for vehicles: 架車 'the bus'. Bus numbers use 號: 八號 'Number 8'. "
              "三號後便 'behind the Number 3'.",
              "This is the measure word for vehicles. Bus numbers use the word for number: Number 8.")
    s.listen("係 唔 係 八 號 呀 ？", "Is it a Number 8?")
    s.explain(*ROLE)
    s.say("As Mrs Wong, say a bus is coming, ask if it's a Number 8, and say you can't see clearly.",
          "有 架 車 嚟 嘞 。 係 唔 係 八 號 呀 ？ 我 睇 唔 清楚 。",
          "There's a bus coming. Is it a Number 8? I can't see clearly.")
    s.say("As Mrs Chan, say it's a Number 3, and there's a Number 8 behind it.",
          "唔 係 八 號 ， 係 三 號 。 後便 有 架 八 號 。", "It's not a Number 8, it's a Number 3. There's a Number 8 behind it.")
    s.say("As Mrs Wong, say: that's right.", "冇錯 。", "That's right.")
    s.character("號")
    s.character("車")
    out.append(s)

    # ---- Session 4: the family (Note 12; Drills 2, 3) ----------------------------------------------------
    s = Session(c, 12, 4, "My family",
                "Name family members and say who is or isn't at home.",
                ["Say 'my husband is not at home'.", "Say 'my son is going to Kowloon'."],
                ["我媽媽, 我爸爸, 我先生, 我太太: no measure word.", "我個仔, 我個女, 我啲仔女: with a measure word."])
    s.explain("Family words.", "Family words.")
    s.explain(*WORDS_FIRST)
    s.word("仔", "It means son.")
    s.word("仔女", "It means children: sons and daughters.")
    s.word("先生", "Here it means husband.")
    s.word("太太", "Here it means wife.")
    s.word("爸爸", "It means father.")
    s.word("女朋友", "It means girlfriend.")
    s.word("男朋友", "It means boyfriend.")
    s.word("家姐", "It means elder sister.")
    s.word("細佬", "It means younger brother.")
    s.explain("Some family words take the owner directly: 我媽媽, 我爸爸, 我先生, 我太太. Others need a measure word: "
              "我個仔 'my son', 我個女 'my daughter', 我啲仔女 'my children'. Brothers and sisters can go either way.",
              "Some family words take the owner directly: my mother, my father, my husband, my wife.",
              "Others need a measure word: my son, my daughter, my children.")
    s.build("我 個 仔 而家 去 九龍 。", "My son is going to Kowloon now.")
    s.build("我 先生 唔 喺 屋企 。", "My husband is not at home.")
    s.build("我 爸爸 唔 喺 屋企 。", "My father is not at home.")
    s.build("我 啲 仔女 唔 喺 屋企 。", "My children are not at home.")
    s.word("度", "After a person, it means their place: at someone's house.")
    s.build("我 先生 帶 啲 仔女 去 黃 太太 度 。", "My husband is taking the children to Mrs Wong's.")
    s.build("佢 個 女朋友 唔 喺 屋企 。", "His girlfriend is not at home.")
    s.listen("我 先生 唔 喺 屋企 。", "My husband is not at home.")
    s.explain(*ROLE)
    s.say("Say your wife is not at home.", "我 太太 唔 喺 屋企 。", "My wife is not at home.")
    s.say("Say your daughter is at school.", "我 個 女|neoi2 喺 學校 。", "My daughter is at school.")
    s.say("Say your elder sister lives in Kowloon.", "我 家姐 喺 九龍 住 。", "My elder sister lives in Kowloon.")
    s.say("Say your younger brother is going to England.", "我 細佬 去 英國 。", "My younger brother is going to England.")
    s.character("仔")
    out.append(s)

    # ---- Session 5: doing what? (Drills 2.3-2.8, 4, 5, 9) ----------------------------------------------
    s = Session(c, 12, 5, "Going to do what?",
                "Ask what someone is going somewhere to do, and say where you work and live.",
                ["Ask 'what is he going to Kowloon to do?'", "Say 'I work in Central' and 'I live at 562 Nathan Road'."],
                ["去 + place + 做咩嘢呀?", "喺 + place + 做事 'work at'."])
    s.explain("Going somewhere to do something.", "Going somewhere to do something.")
    s.explain(*WORDS_FIRST)
    s.word("做", "It means do, work, or make.")
    s.build("佢 去 九龍 做 咩嘢 呀 ？", "What is he going to Kowloon to do?")
    s.build("佢 去 九龍 探 朋友 。", "He's going to Kowloon to see a friend.")
    s.word("醫生", "It means a doctor.")
    s.word("睇醫生", "It means see a doctor.")
    s.build("佢 接 佢 個 女|neoi2 去 睇醫生 。", "She's meeting her daughter to take her to the doctor.")
    s.word("嘢", "It means things, or stuff.")
    s.word("買嘢", "It means go shopping.")
    s.build("你 同 邊個 去 買嘢 呀 ？", "Who are you going shopping with?")
    s.word("做事", "It means work, or have a job.")
    s.build("你 喺 邊度 做事 呀 ？", "Where do you work?")
    s.build("我 喺 中環 做事 。", "I work in Central.")
    s.word("彌敦道", "It is Nathan Road, in Kowloon.")
    s.word("樓|lau2", "It means a floor of a building.")
    s.build("我 住 喺 彌敦道 五 百 六 十 二 號 三 樓|lau2 。", "I live at 562 Nathan Road, on the third floor.")
    s.explain("Floors are counted from the ground: the ground floor is 一樓, so 三樓 is what British English calls the "
              "second floor. 喺 + place + 做事 'work at'.",
              "Floors are counted from the ground floor, as in America. In Hong Kong English, floors are counted the British way.")
    s.listen("你 喺 邊度 做事 呀 ？", "Where do you work?")
    s.explain(*ROLE)
    s.say("Ask where Miss Wong is going.", "黃 小姐 去 邊度 呀 ？", "Where is Miss Wong going?")
    s.say("Say she's going to Hong Kong.", "佢 去 香港 。", "She's going to Hong Kong.")
    s.say("Ask what she's going to Hong Kong to do.", "去 香港 做 咩嘢 呀 ？", "What's she going to Hong Kong to do?")
    s.say("Say she's going to see a friend.", "去 探 朋友 。", "She's going to see a friend.")
    s.say("Say your father works at the Bank of America.", "我 爸爸 喺 美國 銀行 做事 。",
          "My father works at the Bank of America.")
    s.character("做")
    s.character("醫生")
    out.append(s)

    # ---- Session 6: follow me; take, bring, with (Notes 6-9; Drills 6, 7, 10-13) -------------------------
    s = Session(c, 12, 6, "Follow me",
                "Ask someone to follow you or not, and say who you're going with or taking somewhere.",
                ["Say 'please follow me' and 'don't follow me'.", "Say 'I'm taking my daughter to school' and 'I'm going with Miss Wong'."],
                ["跟住 alone; 跟 before another verb.", "送 'take and leave'; 帶 'take along'; 同 'with'."])
    s.explain("Following, taking, and going with someone.", "Following, taking, and going with someone.")
    s.explain(*WORDS_FIRST)
    s.build("唔該 你 跟住 我 嚟 啦 。", "Please follow me.")
    s.review("唔好")
    s.build("唔好 跟住 我 嚟 啦 。", "Don't follow me, please.")
    s.word("跟", "It means follow, before another verb.")
    s.build("使 唔 使 跟 你 去 呀 ？", "Should I follow you?")
    s.word("送", "It means take someone to a place and leave them there.")
    s.build("我 送 我 個 女|neoi2 去 學校 。", "I'm taking my daughter to school.")
    s.build("我 同 黃 小姐 去 。", "I'm going with Miss Wong.")
    s.build("黃 太太 唔 同 我 太太 去 。", "Mrs Wong isn't going with my wife.")
    s.build("我 唔 想 同 李太 去 。", "I don't want to go with Mrs Lee.")
    s.explain("跟住 'follow' can be the only verb; 跟 must have another verb after it: 跟你去. 送 'see someone to a place and "
              "leave them'; 帶 'take along' (they stay with you). 同 'with' has a negative: 唔同我去 'not going with me'.",
              "Follow, on its own, can be the only verb. The short form must have another verb after it.",
              "Take and leave, versus take along. With has a negative: not going with me.")
    s.build("佢 帶 我 去 買嘢 。", "She took me shopping.")
    s.listen("唔該 你 跟住 我 嚟 啦 。", "Please follow me.")
    s.explain(*ROLE)
    s.say("Ask who he's going shopping with.", "你 同 邊個 去 買嘢 呀 ？", "Who are you going shopping with?")
    s.say("Say you're going with your wife.", "我 同 我 太太 去 。", "I'm going with my wife.")
    s.say("Say you're taking your son to Dr Chan's.", "我 送 我 個 仔 去 陳 醫生 度 。", "I'm taking my son to Dr Chan's.")
    s.say("Ask if you should follow him.", "使 唔 使 跟 你 去 呀 ？", "Should I follow you?")
    s.character("送")
    out.append(s)

    # ---- Session 7: isn't it? Say It in Cantonese (Note 13; Drills 14, 15; Say It) ----------------------
    s = Session(c, 12, 7, "You don't have a phone, do you?",
                "Answer negative questions the Cantonese way, say what is in front and behind, and talk about where people are going.",
                ["Answer 'you don't have a phone, do you?'", "Say 'in front of the bank' and 'behind my office'."],
                ["係呀 agrees with the question: 係呀, 冇電話 'right, no phone'.", "前便 'in front'; 後便 'behind'."])
    s.explain("Answering a negative question.", "Answering a negative question.")
    s.build("你 屋企 冇 電話 啊 ？", "Your house doesn't have a phone, does it?")
    s.build("係 呀 。 冇 電話 。", "That's right. There's no phone.")
    s.build("唔 係 。 有 電話 。", "Not so! We do have one.")
    s.explain("To a negative question, 係呀 'that's right' agrees with it: 係呀, 冇電話 means 'no, we don't'. "
              "唔係 disagrees: 唔係, 有電話 'yes, we do'.",
              "To a negative question, that's right agrees with it: right, no phone. In English you would say no.",
              "Not so disagrees with it: in English, yes we do.")
    s.word("前便", "It means in front.")
    s.build("我 寫字樓 後便 有 個 車站 。", "Behind my office there's a bus stop.")
    s.build("陳 小姐 屋企 前便 有 間 銀行 。", "In front of Miss Chan's house there's a bank.")
    s.listen("係 呀 。 冇 電話 。", "That's right. There's no phone.")
    s.explain("Say it in Cantonese (FSI section V). You speak to the person sitting next to you.",
              "Say it in Cantonese. You speak to the person sitting next to you, and they respond.")
    s.say("Greet Mr Lee: where is he going?", "呀 ， 李 先生 ， 去 邊度 呀 ？", "Ah, Mr Lee, where are you going?")
    s.say("He says he's going to work: how about you?", "返工 。 你 呢 ？", "I'm going to work. How about you?")
    s.say("Say you're going to Kowloon to buy something.", "我 去 九龍 買嘢 。", "I'm going to Kowloon to buy something.")
    s.say("Ask where he lives.", "你 喺 邊度 住 呀 ？", "Where do you live?")
    s.say("He says he lives in Central.", "我 喺 中環 住 。", "I live in Central.")
    s.say("Say you're taking your daughter to see the doctor.", "我 帶 我 個 女|neoi2 去 睇醫生 。",
          "I'm taking my daughter to see the doctor.")
    s.say("Say: you don't have a phone at home, do you?", "你 屋企 冇 電話 啊 ？", "You don't have a phone at home, do you?")
    s.say("He says that's right, they don't.", "係 呀 ， 冇 電話 。", "That's right, we don't have one.")
    s.say("Ask where the Number 8 bus stop is.", "八 號 車 嘅 車站 喺 邊度 呀 ？", "Where is the Number 8 bus stop?")
    s.say("He says it's in front of the bank.", "喺 銀行 前便 。", "It's in front of the bank.")
    s.say("Ask if her boyfriend is going with her.", "你 男朋友 同 唔 同 你 去 呀 ？", "Is your boyfriend going with you?")
    s.character("前便")
    out.append(s)
    return out
