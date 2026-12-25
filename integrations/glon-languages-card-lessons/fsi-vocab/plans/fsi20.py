"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 20: by ship or by plane (Vol. 2 pp. 93-120).

Mr Ma asks Miss Lee about her boss Mr Cheung and his family: why they went to
America ahead of him, by ship, and how he will follow by plane. The grammar is
verb-得 'able to' (去得, 唔去得), 因為…所以… 'because…so…', 而且 'furthermore',
點解? 'why?', 要 + time 'it takes', approximate numbers (三四, 十幾), fractions
(三個半鐘頭, 半個鐘頭), 每 'every', duplicated measures (日日, 個個禮拜 都…),
voyage measures (班 for flights, 架 for the aircraft), …之後返嚟 'back in …'.
Source sections: Basic Conversation, Notes 1-5, Drills 1-20, Say It in Cantonese.
"""
CHAPTER = 20
UNIT = {
    "mainUnitId": "main-1", "number": 20, "title": "FSI 20 — By ship or by plane",
    "level": "intermediate", "sourceCourse": "FSI Cantonese Basic Course, Volume 2 (1970)",
    "sourceLessonNumber": 20, "sourcePages": "93-120",
    "description": ("Vocabulary-first conversion of FSI Lesson 20: travel by ship, plane, train and bus, reasons and "
                    "consequences, how long a journey takes, approximate numbers and 'every'. Covers the Basic "
                    "Conversation, Notes, Drills and Say It in Cantonese."),
}

WORDS = {
    "遲": ("ci4", "late; later", "adjective"),
    "分鐘": ("fan1 zung1", "minute", "noun"),
    "哦": ("o4", "oh! (I see)", "interjection"),
    "家人": ("gaa1 jan4", "family; family members", "noun"),
    "有人": ("jau5 jan4", "someone; somebody", "pronoun"),
    "點解": ("dim2 gaai2", "why?", "question word"),
    "去得": ("heoi3 dak1", "be able to go", "verb"),
    "唔去得": ("m4 heoi3 dak1", "be unable to go", "verb"),
    "得|dak1": ("dak1", "verb suffix: able to", "particle", "FSI -dāk."),
    "船": ("syun4", "ship; boat", "noun"),
    "搭船": ("daap3 syun4", "take a ship", "verb"),
    "趕唔切": ("gon2 m4 cit3", "not have time; not make it in time", "phrase", "FSI gón m̀h chit."),
    "飛機": ("fei1 gei1", "airplane", "noun"),
    "搭飛機": ("daap3 fei1 gei1", "take a plane; fly", "verb"),
    "怕": ("paa3", "be afraid of", "verb"),
    "因為": ("jan1 wai6", "because", "conjunction"),
    "所以": ("so2 ji5", "so; therefore", "conjunction"),
    "而且": ("ji4 ce2", "furthermore; moreover", "conjunction"),
    "原來": ("jyun4 loi4", "so (it turns out); the reason is", "adverb"),
    "每": ("mui5", "every; each", "determiner"),
    "班": ("baan1", "measure word for a flight or sailing (a trip)", "classifier"),
    "開": ("hoi1", "leave; set off (of vehicles)", "verb"),
    "巴士": ("baa1 si2", "bus", "noun"),
    "火車": ("fo2 ce1", "train", "noun"),
    "纜車": ("laam6 ce1", "the Peak Tram; cable car", "noun"),
    "行路": ("haang4 lou6", "walk; go on foot", "verb"),
    "機場": ("gei1 coeng4", "airport", "noun"),
    "新界": ("san1 gaai3", "the New Territories", "name"),
    "山頂": ("saan1 deng2", "the Peak", "name"),
    "慢": ("maan6", "slow", "adjective"),
    "日日": ("jat6 jat6", "every day", "phrase"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: why didn't they go together? (BC 1-8; Note 1) ----------------------------------------------
    s = Session(c, 20, 1, "Why didn't they go together?",
                "Pass on news, ask why, and say someone couldn't get away.",
                ["Say 'somebody told me Mr Cheung's family went back to America yesterday'.",
                 "Ask 'why didn't they go with Mr Cheung?' and answer 'he couldn't get away'."],
                ["點解? 'why?'; 同…一齊 'together with'.", "Verb + 得 'able to': 去得, 唔去得."])
    s.explain("FSI Lesson 20. Mr Ma asks Miss Lee about her boss, Mr Cheung, and his family.",
              "Lesson twenty. Mr Ma asks Miss Lee about her boss, Mr Cheung, and his family.")
    s.explain(*WORDS_FIRST)
    s.word("家人", "It means family members.")
    s.word("有人", "It means somebody.")
    s.build("有人 講 我 聽 張 先生 嘅 家人 琴日 返去 美國 。",
            "Somebody told me Mr Cheung's family went back to America yesterday.")
    s.build("係 呀 。", "That's right.")
    s.word("點解", "It means why?")
    s.build("佢哋 點解 唔 同 張 先生 一齊 去 呢|ne1 ？", "Why didn't they go with Mr Cheung?")
    s.word("得|dak1", "After a verb, it means able to.", new_meaning=True)
    s.word("唔去得", "It means unable to go.")
    s.build("張 先生 呢 幾 日 都 唔去得 呀 。", "Mr Cheung couldn't get away these few days.")
    s.build("點解 唔去得 呀 ？", "Why couldn't he go?")
    s.build("佢 呢排 都 好 唔得閒 。", "He's been awfully busy recently.")
    s.explain("Verb + 得 means 'able to': 去得 'can go', 唔去得 'can't go'. 有人講我聽… 'somebody told me…'. "
              "唔 + verb here means 'wouldn't': 點解唔同張先生一齊去? 'why wouldn't they go with him?'",
              "A verb with this suffix means able to: can go, can't go.",
              "Somebody told me, is the way to pass on news.")
    s.listen("佢哋 點解 唔 同 張 先生 一齊 去 呢|ne1 ？", "Why didn't they go with Mr Cheung?")
    s.explain(*ROLE)
    s.say("You are Mr Ma. Say somebody told you Mr Cheung's family went back to America yesterday.",
          "有人 講 我 聽 張 先生 嘅 家人 琴日 返去 美國 。", "Somebody told me Mr Cheung's family went back to America yesterday.")
    s.say("Ask why they didn't go with Mr Cheung.", "佢哋 點解 唔 同 張 先生 一齊 去 呢|ne1 ？", "Why didn't they go with Mr Cheung?")
    s.say("You are Miss Lee. Say Mr Cheung couldn't get away these few days.", "張 先生 呢 幾 日 都 唔去得 呀 。",
          "Mr Cheung couldn't get away these few days.")
    s.say("As Mr Ma, ask why he couldn't go.", "點解 唔去得 呀 ？", "Why couldn't he go?")
    s.say("As Miss Lee, say he's been awfully busy recently.", "佢 呢排 都 好 唔得閒 。", "He's been awfully busy recently.")
    s.character("點解")
    out.append(s)

    # ---- Session 2: because she's afraid of flying (BC 9-14; Note 2) -----------------------------------------------
    s = Session(c, 20, 2, "Afraid of flying",
                "Give a reason and its consequence, and say what happens if you wait.",
                ["Say 'if they waited until he was free, there wouldn't be time to take a ship'.",
                 "Say 'because Mrs Cheung is afraid of flying, she went first with the children by ship'."],
                ["因為…，所以… 'because…, so…'.", "而且 'furthermore'; 先 'first'."])
    s.explain("Why did the family go by ship?", "Why did the family go by ship?")
    s.explain(*WORDS_FIRST)
    s.word("船", "It means a ship.")
    s.review("搭")
    s.word("搭船", "It means take a ship.")
    s.word("趕唔切", "It means not have time, not make it.")
    s.build("如果 等 佢 得閒 嗰陣 ， 就 趕唔切 搭船 嘅 嘞 。",
            "If they waited until he was free, then there wouldn't be time to take a ship.")
    s.word("飛機", "It means an airplane.")
    s.word("搭飛機", "It means take a plane.")
    s.word("怕", "It means be afraid of.")
    s.word("因為", "It means because.")
    s.word("所以", "It means so, or therefore.")
    s.word("而且", "It means furthermore.")
    s.build("而且 因為 張 太太 好 怕 搭飛機 嘅 ， 所以 佢 同 啲 細路哥 搭船 去 先 。",
            "Furthermore, since Mrs Cheung is afraid of flying, she went first with the children by ship.")
    s.build("張 先生 下個 禮拜 三 先至 搭飛機 去 。", "Mr Cheung will go by plane next Wednesday.")
    s.explain("因為 'because' and 所以 'so' link two clauses, the reason first. You can use one or both. "
              "先 at the end of a clause means 'first, ahead of others'.",
              "Because, and so, link two clauses, the reason first. You can use one or both.",
              "First, at the end of a clause, means ahead of the others.")
    s.listen("張 先生 下個 禮拜 三 先至 搭飛機 去 。", "Mr Cheung will go by plane next Wednesday.")
    s.explain(*ROLE)
    s.say("As Miss Lee, say if they waited until he was free, there wouldn't be time to take a ship.",
          "如果 等 佢 得閒 嗰陣 ， 就 趕唔切 搭船 嘅 嘞 。", "If they waited until he was free, there wouldn't be time to take a ship.")
    s.say("Say Mrs Cheung is afraid of flying, so she went first with the children by ship.",
          "因為 張 太太 好 怕 搭飛機 ， 所以 佢 同 啲 細路哥 搭船 去 先 。",
          "Because Mrs Cheung is afraid of flying, she went first with the children by ship.")
    s.say("Say Mr Cheung will fly next Wednesday.", "張 先生 下個 禮拜 三 先至 搭飛機 去 。", "Mr Cheung will go by plane next Wednesday.")
    s.say("Say you work in Kowloon, so you wouldn't like to live in Hong Kong.", "我 喺 九龍 做事 ， 所以 我 唔 想 喺 香港 住 。",
          "I work in Kowloon, so I wouldn't like to live in Hong Kong.")
    s.character("飛機")
    out.append(s)

    # ---- Session 3: how long does it take? (BC 15-18; Notes 3a-d) ----------------------------------------------------
    s = Session(c, 20, 3, "How long does it take?",
                "Ask and say how long a journey takes, with fractions and rough numbers.",
                ["Ask 'how long does it take by plane?' and answer 'only a little over one day'.",
                 "Say 'by ship it takes more than ten days'."],
                ["要 + time 'it takes'.", "多啲 'a little over'; 十幾 'ten and some'; 個半 'and a half'."])
    s.explain("How long by plane, and how long by ship?", "How long by plane, and how long by ship?")
    s.explain(*WORDS_FIRST)
    s.word("原來", "It means: so it turns out, the reason is.")
    s.word("哦", "It means: oh, I see.")
    s.build("哦 ， 原來 係 噉 嘅 。", "Oh, so that's the reason.")
    s.build("搭飛機 要 幾耐 呀 ？", "How long does it take by plane?")
    s.build("一 日 多 啲 啫 。", "Only a little over one day.")
    s.build("搭船 就 要 十 幾 日 嘅 喇 。", "If you take a ship, then it takes more than ten days.")
    s.build("三 個 鐘頭", "three hours")
    s.build("三 個 幾 鐘頭", "three hours and some")
    s.build("三 個 半 鐘頭", "three and a half hours")
    s.build("半 個 鐘頭", "half an hour")
    s.build("三 四 日", "three or four days")
    s.build("二 十 幾 個 人", "twenty-some people")
    s.explain("要 + time means 'it takes'. 幾 after ten, twenty, a hundred means 'and some': 十幾日 'more than ten days'. "
              "半 'half' and 幾 'some' go after the measure word: 三個半鐘頭. Neighbouring numbers give a rough count: 三四日.",
              "Takes, plus a time, means it takes that long.",
              "Some, after ten, means more than ten. Half goes after the measure word: three and a half hours.",
              "Two neighbouring numbers give a rough count: three or four days.")
    s.listen("搭飛機 要 幾耐 呀 ？", "How long does it take by plane?")
    s.explain(*ROLE)
    s.say("As Mr Ma, say oh, so that's the reason. Ask how long it takes by plane.", "哦 ， 原來 係 噉 嘅 。 搭飛機 要 幾耐 呀 ？",
          "Oh, so that's the reason. How long does it take by plane?")
    s.say("As Miss Lee, say only a little over a day: by ship more than ten days.", "一 日 多 啲 啫 。 搭船 就 要 十 幾 日 嘅 喇 。",
          "Only a little over one day. By ship it takes more than ten days.")
    s.say("Say it takes about two and a half hours.", "要 兩 個 半 鐘頭 左右 。", "It takes about two and a half hours.")
    s.say("Say there were thirty-some people.", "有 三 十 幾 個 人 。", "There were thirty-some people.")
    s.character("船")
    out.append(s)

    # ---- Session 4: flights (BC 19-24; Note 5) -----------------------------------------------------------------------
    s = Session(c, 20, 4, "How many flights a week?",
                "Ask how many flights there are and when one leaves, and say you'd have to ask.",
                ["Ask 'how many flights a week are there to America?'", "Say 'I don't know: you'll have to ask him'."],
                ["每 'every'; 班 for a flight or sailing.", "開 'leave' (of vehicles)."])
    s.explain("Flights to America.", "Flights to America.")
    s.explain(*WORDS_FIRST)
    s.word("每", "It means every.")
    s.word("班", "It is the measure word for a flight or a sailing.")
    s.build("每 個 禮拜 有 幾 多 班 飛機 去 美國 呀 ？", "How many flights each week are there going to America?")
    s.build("一 日 有 三 四 班 喇 。", "There are three or four flights a day.")
    s.word("開", "Of planes and trains, it means leave.")
    s.build("張 先生 搭 嗰 班 幾時 開 呀 ？", "The flight Mr Cheung is taking: when does it leave?")
    s.build("我 唔知 㗎 。 要 問 吓 佢 先至 知 喇 。", "I don't know. You'll have to ask him to find out.")
    s.build("嗰 架 飛機 坐 得 幾 多 人 呀 ？", "How many people does that plane seat?")
    s.build("嗰 班 飛機 幾 點 鐘 開 呀 ？", "When does that flight leave?")
    s.explain("The aircraft takes 架; the flight, the trip, takes 班: 嗰架飛機 'that plane', 嗰班飛機 'that flight'. "
              "要問吓佢先至知 'you'll only know when you ask him'.",
              "The plane itself takes one measure word. The flight, the trip, takes another.",
              "You will only know once you ask him.")
    s.listen("每 個 禮拜 有 幾 多 班 飛機 去 美國 呀 ？", "How many flights each week are there going to America?")
    s.explain(*ROLE)
    s.say("As Mr Ma, ask how many flights a week there are to America.", "每 個 禮拜 有 幾 多 班 飛機 去 美國 呀 ？",
          "How many flights each week are there going to America?")
    s.say("As Miss Lee, say three or four a day.", "一 日 有 三 四 班 喇 。", "There are three or four flights a day.")
    s.say("As Mr Ma, ask when Mr Cheung's flight leaves.", "張 先生 搭 嗰 班 幾時 開 呀 ？", "When does Mr Cheung's flight leave?")
    s.say("As Miss Lee, say you don't know: he'll have to ask him.", "我 唔知 㗎 。 要 問 吓 佢 先至 知 喇 。",
          "I don't know. You'll have to ask him to find out.")
    s.character("每")
    out.append(s)

    # ---- Session 5: by bus, by train (Drills 1, 16; Notes 4-5) ----------------------------------------------------------
    s = Session(c, 20, 5, "By bus, by train",
                "Say how you travel, and which is faster.",
                ["Say 'Mrs Lee went by bus' and ask 'where is that bus going?'", "Say 'it's faster by train: just an hour and a half'."],
                ["坐 / 搭 + vehicle 'go by'; 行路 'walk'.", "每 / 日日 'every (day)'."])
    s.explain("Getting around.", "Getting around.")
    s.explain(*WORDS_FIRST)
    s.word("巴士", "It means a bus.")
    s.build("李 太太 坐 巴士 。", "Mrs Lee went by bus.")
    s.build("嗰 班 巴士 去 邊度 呀 ？", "Where is that bus going?")
    s.word("火車", "It means a train.")
    s.build("我哋 坐 火車 去 。", "We're going by train.")
    s.word("纜車", "It means the Peak Tram.")
    s.word("山頂", "It means the Peak.")
    s.build("你 想 坐 巴士 去 山頂 ， 定係 坐 纜車 呀 ？", "Would you prefer to take the bus to the Peak, or the Peak Tram?")
    s.word("行路", "It means walk.")
    s.build("行路 去 天星碼頭 要 幾耐 呀 ？", "How long does it take to walk to the Star Ferry?")
    s.word("分鐘", "It means a minute.")
    s.build("行路 要 二 十 分鐘 左右 。", "It takes about twenty minutes to walk.")
    s.review("快")
    s.word("慢", "It means slow.")
    s.build("坐 火車 快 啲 ， 一 個 半 鐘頭 啫 。", "It's faster by train: just an hour and a half.")
    s.word("日日", "It means every day.")
    s.build("佢 日日 都 學 廣東話 。", "He studies Cantonese every day.")
    s.build("佢 每 年 都 去 美國 一 次 。", "Every year he goes to America once.")
    s.explain("坐 or 搭 + vehicle: 坐巴士 'go by bus', 搭船 'go by ship'. A doubled measure means 'every, without exception', "
              "with 都 before the verb: 日日都學. 每 does the same before a number: 每年都去一次.",
              "Sit or take, plus a vehicle, means go by that vehicle.",
              "A doubled measure word means every, with also before the verb: every day he studies.")
    s.listen("坐 火車 快 啲 ， 一 個 半 鐘頭 啫 。", "It's faster by train: just an hour and a half.")
    s.explain(*ROLE)
    s.say("Ask how many hours a day they study Cantonese.", "你 每 日 學 幾 多 個 鐘頭 廣東話 呀 ？",
          "How many hours a day do you study Cantonese?")
    s.say("They say every day five or six hours.", "日日 都 學 五 六 個 鐘頭 。", "Every day I study five or six hours.")
    s.say("Say it takes more than two hours by car.", "坐 車 要 兩 個 幾 鐘頭 。", "It takes more than two hours by car.")
    s.say("Say it's so slow by ship.", "搭船 好 慢 。", "It's so slow to go by ship.")
    s.character("火車")
    out.append(s)

    # ---- Session 6: back in an hour (Drills 17-20) ---------------------------------------------------------------------
    s = Session(c, 20, 6, "Back in an hour",
                "Say when someone will be back, and ask why someone did or didn't do something.",
                ["Say 'he'll be back in an hour: please call back later'.", "Ask 'why didn't he go swimming with his wife yesterday?'"],
                ["Time + 之後 + 返嚟 'back in…'.", "點解 + 冇 / 唔 + verb?"])
    s.explain("Back in a while.", "Back in a while.")
    s.build("佢 一 個 鐘頭 之後 返嚟 。", "He'll be back in an hour.")
    s.word("遲", "It means late. Later is late a little.")
    s.build("唔該 你 遲 啲 再 打電話 嚟 。", "Please call back later.")
    s.build("佢 去 咗 美國 ， 或者 三 個 月 之後 返嚟 。", "He's gone to America, and will probably be back in three months.")
    s.build("佢 琴日 點解 冇 同 太太 去 游水 呀 ？", "Why didn't he go swimming with his wife yesterday?")
    s.build("佢 琴日 點解 唔 同 太太 去 游水 呀 ？", "Why wouldn't he go swimming with his wife yesterday?")
    s.build("佢 以前 每 年 都 去 兩 次 ， 不過 今年 一 次 都 未 去 過 。",
            "Formerly he went twice every year, but this year he hasn't gone even once.")
    s.word("機場", "It means the airport.")
    s.build("我 去 機場 送 佢 。", "I'm going to the airport to see him off.")
    s.word("新界", "It means the New Territories.")
    s.build("佢 每 兩 個 禮拜 去 新界 一 次 。", "He goes to the New Territories once every two weeks.")
    s.explain("Time + 之後 + verb says when, from now: 一個鐘頭之後返嚟 'back in an hour'. With 點解, 冇 asks why someone "
              "didn't; 唔 asks why they wouldn't. 一次都未 'not even once'.",
              "A time, then after, then the verb, says when, counting from now: back in an hour.",
              "Why, with not have, asks why someone didn't. Why, with not, asks why they wouldn't.")
    s.listen("佢 一 個 鐘頭 之後 返嚟 。", "He'll be back in an hour.")
    s.explain(*ROLE)
    s.say("Ask when Mr Lee will be back.", "李 先生 幾時 返嚟 呀 ？", "When will Mr Lee be back?")
    s.say("Say he'll be back in an hour: please call later.", "佢 一 個 鐘頭 之後 返嚟 。 唔該 你 遲 啲 再 打電話 嚟 。",
          "He'll be back in an hour. Please call back later.")
    s.say("Ask why she didn't phone you.", "佢 點解 冇 打電話 畀 我 呀 ？", "Why didn't she phone me?")
    s.say("Say she goes to the New Territories once every week.", "佢 每 個 禮拜 去 新界 一 次 。",
          "She goes to the New Territories once every week.")
    s.character("機場")
    out.append(s)

    # ---- Session 7: Say It in Cantonese ----------------------------------------------------------------------------------
    s = Session(c, 20, 7, "Ship or plane?",
                "Talk about journeys, how long they take, and why you travel the way you do.",
                ["Ask how long a trip takes and answer with rough numbers.", "Explain why you're taking a ship, not a plane."],
                ["要 + time; 幾 / 半 / 多啲.", "因為…，所以…; 點解?"])
    s.explain("Say it in Cantonese (FSI section V). You speak to the person sitting next to you.",
              "Say it in Cantonese. You speak to the person sitting next to you, and they reply.")
    s.say("Ask how many planes to the US there are a day.", "一 日 有 幾 多 班 飛機 去 美國 呀 ？",
          "How many planes to the US are there a day?")
    s.say("They say four or five a day.", "一 日 有 四 五 班 。", "There are four or five a day.")
    s.say("Say it takes about fifteen minutes to cross the harbour by ferry.", "搭船 過海 要 十 五 分鐘 左右 。",
          "It takes about fifteen minutes to cross the harbour by ferry.")
    s.say("They say not so: only ten minutes.", "唔 係 ， 淨係 要 十 分鐘 啫 。", "Not so! It takes only ten minutes.")
    s.say("Ask how long they have studied English.", "你 學 咗 英文 幾耐 呀 ？", "How long have you studied English?")
    s.say("They say more than two years.", "兩 年 幾 。", "More than two years.")
    s.say("Ask how long it takes by ship from Hong Kong to Japan.", "由 香港 搭船 去 日本 要 幾耐 呀 ？",
          "How long does it take by ship from Hong Kong to Japan?")
    s.say("They say a little over five days.", "五 日 多 啲 。", "A little over five days.")
    s.say("Ask why they didn't go to Taiwan with their family.", "你 點解 冇 同 你 家人 去 台灣 呀 ？",
          "How come you didn't go with your family to Taiwan?")
    s.say("They say they've been very busy recently, so they couldn't go.", "我 呢排 好 唔得閒 ， 所以 唔去得 。",
          "I've been very busy recently, and so I couldn't go.")
    s.say("Ask why they are going by ship: it's so slow.", "搭船 好 慢 ， 你 點解 搭船 去 呀 ？",
          "It's so slow to go by ship. Why are you going by ship?")
    s.say("They say because they're afraid of flying.", "因為 我 怕 搭飛機 。", "Because I'm afraid of taking planes.")
    s.character("快")
    out.append(s)
    return out
