"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 18: before, after and how long (Vol. 2 pp. 44-63).

A university student waiting for his girlfriend talks to her elder sister: where
he is from, how long he has lived in Hong Kong, where he studied before, and what
he will do after he graduates. The grammar is …之前 'before', …之後 'after',
…嗰陣 'when', 以前/以後 'previously/afterwards', time spent after the verb
(住咗兩年, 讀咗兩年英文, 學過三年英文), 幾耐? 'how long?', time since
(結咗婚一年), 希望 'hope', 如果…就 'if…then'.
Source sections: Basic Conversation, Notes 1-7, Drills 1-15, Say It in Cantonese.
"""
CHAPTER = 18
UNIT = {
    "mainUnitId": "main-1", "number": 18, "title": "FSI 18 — Before, after and how long",
    "level": "intermediate", "sourceCourse": "FSI Cantonese Basic Course, Volume 2 (1970)",
    "sourceLessonNumber": 18, "sourcePages": "44-63",
    "description": ("Vocabulary-first conversion of FSI Lesson 18: before, after and when clauses, how long something "
                    "has lasted, studying and plans after graduation. Covers the Basic Conversation, Notes, Drills "
                    "and Say It in Cantonese."),
}

WORDS = {
    "廣州": ("gwong2 zau1", "Canton (Guangzhou)", "name"),
    "幾耐": ("gei2 noi6", "how long?", "phrase"),
    "左右": ("zo2 jau6", "about; approximately (after a number)", "phrase",
             "FSI 兩年度 (-dóu 'approximately'); this course uses the common 左右. Tutor to advise."),
    "至少": ("zi3 siu2", "at least", "adverb"),
    "大學": ("daai6 hok6", "university", "noun"),
    "畢業": ("bat1 jip6", "graduate", "verb"),
    "之前": ("zi1 cin4", "before (at the end of a clause)", "conjunction"),
    "以前": ("ji5 cin4", "previously; before", "adverb"),
    "台灣": ("toi4 waan1", "Taiwan", "name"),
    "嗰陣": ("go2 zan6", "when; at the time (at the end of a clause)", "conjunction", "FSI gójahn / góján."),
    "台北": ("toi4 bak1", "Taipei", "name"),
    "之後": ("zi1 hau6", "after (at the end of a clause)", "conjunction"),
    "以後": ("ji5 hau6", "afterwards", "adverb"),
    "決定": ("kyut3 ding6", "decide", "verb"),
    "希望": ("hei1 mong6", "hope", "verb"),
    "留學": ("lau4 hok6", "study abroad", "verb"),
    "如果": ("jyu4 gwo2", "if", "conjunction"),
    "搵嘢做": ("wan2 je5 zou6", "look for a job", "phrase"),
    "結婚": ("git3 fan1", "get married", "verb"),
    "搬屋": ("bun1 uk1", "move house", "verb"),
    "結": ("git3", "tie; the verb part of get married", "verb"),
    "婚": ("fan1", "marriage; the object part of get married", "noun"),
    "搬": ("bun1", "move (house, things)", "verb"),
    "大陸": ("daai6 luk6", "the mainland (of China)", "name"),
    "澳門": ("ou3 mun2", "Macau", "name"),
    "波": ("bo1", "ball", "noun"),
    "鐘頭": ("zung1 tau4", "hour", "noun"),
    "冇幾耐": ("mou5 gei2 noi6", "not very long", "phrase"),
    "字": ("zi6", "a five-minute period (on the clock)", "noun",
           "FSI 兩個字 'ten minutes': each 字 is a numeral on the clock face."),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: how long have you been here? (BC 1-6) ----------------------------------------------------
    s = Session(c, 18, 1, "How long have you lived here?",
                "Say where you are from, how long you have lived somewhere, and how long you plan to stay.",
                ["Ask 'how long have you lived in Hong Kong?' and answer 'about two years'.",
                 "Say 'I've studied two years at the university; one more year and I'll graduate'."],
                ["Time spent comes after the verb: 住咗兩年.", "幾耐? 'how long?'; 至少 'at least'."])
    s.explain("FSI Lesson 18. A university student, waiting for his girlfriend, talks to her elder sister.",
              "Lesson eighteen. A university student, waiting for his girlfriend, talks to her elder sister.")
    s.explain(*WORDS_FIRST)
    s.build("你 係 邊度 人 呀 ？", "Where are you from?")
    s.word("廣州", "It is the city of Canton.")
    s.build("廣州 。", "Canton.")
    s.word("幾耐", "It means how long?")
    s.build("你 喺 香港 住 咗 幾耐 呀 ？", "How long have you lived in Hong Kong?")
    s.word("左右", "After a number, it means about.")
    s.build("兩 年 左右 。", "About two years.")
    s.build("你 打算 重 住 幾耐 呀 ？", "How much longer do you plan to stay?")
    s.word("至少", "It means at least.")
    s.build("至少 一 年 。", "At least a year.")
    s.word("大學", "It means a university.")
    s.build("我 讀 咗 兩 年 大學 喇 。", "I've studied two years at the university.")
    s.word("畢業", "It means graduate.")
    s.build("重 有 一 年 就 畢業 。", "I still have another year, then I'll graduate.")
    s.explain("How long something lasted comes after the verb, with 咗: 住咗兩年 'lived two years', 讀咗兩年大學 'studied "
              "two years at university'. 喇 at the end means it is still going on.",
              "How long something lasted comes after the verb: lived two years. Studied two years at the university.",
              "The particle at the end means it is still going on.")
    s.listen("你 喺 香港 住 咗 幾耐 呀 ？", "How long have you lived in Hong Kong?")
    s.explain(*ROLE)
    s.say("You are the elder sister. Ask where he is from.", "你 係 邊度 人 呀 ？", "Where are you from?")
    s.say("Ask how long he has lived in Hong Kong.", "你 喺 香港 住 咗 幾耐 呀 ？", "How long have you lived in Hong Kong?")
    s.say("You are the student. Say about two years.", "兩 年 左右 。", "About two years.")
    s.say("As the sister, ask how much longer he plans to stay.", "你 打算 重 住 幾耐 呀 ？", "How much longer do you plan to stay?")
    s.say("As the student, say at least a year: you've studied two years, one more and you'll graduate.",
          "至少 一 年 。 我 讀 咗 兩 年 大學 喇 。 重 有 一 年 就 畢業 。",
          "At least a year. I've studied two years at the university. One more year, then I'll graduate.")
    s.character("大學")
    out.append(s)

    # ---- Session 2: before I came to Hong Kong (BC 7-12; Notes 1a-b, 2) ---------------------------------------
    s = Session(c, 18, 2, "Before I came to Hong Kong",
                "Say what you did before something else, and where you were at the time.",
                ["Say 'before I came to Hong Kong, I studied in Taiwan'.", "Ask 'when you were in Taiwan, where did you live?'"],
                ["Clause + 之前 'before…'; clause + 嗰陣 'when…'.", "以前 'previously'."])
    s.explain("Where did he study before?", "Where did he study before?")
    s.explain(*WORDS_FIRST)
    s.word("以前", "It means previously, or before.")
    s.build("你 以前 喺 邊度 讀 書 呀 ？", "Where did you study before?")
    s.word("之前", "At the end of a clause, it means before.")
    s.word("台灣", "It means Taiwan.")
    s.build("我 未 嚟 香港 之前 ， 我 喺 台灣 讀 書 。", "Before I came to Hong Kong, I studied in Taiwan.")
    s.build("喺 嗰度 住 咗 幾 年 。", "I lived there for several years.")
    s.word("嗰陣", "At the end of a clause, it means when, at the time.")
    s.build("你 喺 台灣 嗰陣 ， 喺 邊度 住 呀 ？", "When you were in Taiwan, where did you live?")
    s.word("台北", "It means Taipei.")
    s.build("喺 台北 。", "In Taipei.")
    s.explain("之前 'before' and 嗰陣 'when' end the first clause; the main clause follows, never the other way round: "
              "我未嚟香港之前，我喺台灣讀書. 未 before the verb is common in a 之前 clause and does not change the meaning.",
              "Before, and when, end the first clause. The main clause always follows.",
              "Not yet, before the verb, is common in a before clause, and does not change the meaning.")
    s.listen("我 未 嚟 香港 之前 ， 我 喺 台灣 讀 書 。", "Before I came to Hong Kong, I studied in Taiwan.")
    s.explain(*ROLE)
    s.say("As the sister, ask where he studied before.", "你 以前 喺 邊度 讀 書 呀 ？", "Where did you study before?")
    s.say("As the student, say before you came to Hong Kong you studied in Taiwan, for several years.",
          "我 未 嚟 香港 之前 ， 我 喺 台灣 讀 書 。 喺 嗰度 住 咗 幾 年 。",
          "Before I came to Hong Kong, I studied in Taiwan. I lived there for several years.")
    s.say("As the sister, ask where he lived when he was in Taiwan.", "你 喺 台灣 嗰陣 ， 喺 邊度 住 呀 ？",
          "When you were in Taiwan, where did you live?")
    s.say("As the student, say in Taipei.", "喺 台北 。", "In Taipei.")
    s.character("以前")
    out.append(s)

    # ---- Session 3: after you graduate (BC 13-16) -------------------------------------------------------------
    s = Session(c, 18, 3, "After you graduate",
                "Say what you hope to do, what you haven't decided, and what you'll do if a plan falls through.",
                ["Say 'it's still not decided, but I hope I can go to England to study'.",
                 "Say 'if I don't go abroad, I'll look for a job here'."],
                ["Clause + 之後 'after…'.", "如果…，就… 'if…, then…'."])
    s.explain("What will he do after university?", "What will he do after university?")
    s.explain(*WORDS_FIRST)
    s.word("之後", "At the end of a clause, it means after.")
    s.build("你 畢業 之後 ， 打算 去 邊度 呀 ？", "After you graduate, what do you plan to do?")
    s.word("決定", "It means decide.")
    s.build("而家 重 未 決定 。", "It's still not decided yet.")
    s.word("希望", "It means hope.")
    s.word("留學", "It means study abroad.")
    s.build("但係 我 希望 可以 去 英國 留學 。", "But I hope to be able to go to England to study.")
    s.word("如果", "It means if.")
    s.word("搵嘢做", "It means look for a job.")
    s.build("如果 唔 去 留學 ， 就 喺 度 搵嘢做 。", "If I don't go abroad to study, I'll look for a job here.")
    s.explain("畢業 'graduate' splits around 咗: 畢咗業之後 'after graduating'. 如果…，就… 'if…, then…'.",
              "Graduate splits around the suffix for done: after graduating.",
              "If, and then: if I don't go abroad, I will look for a job here.")
    s.listen("如果 唔 去 留學 ， 就 喺 度 搵嘢做 。", "If I don't go abroad to study, I'll look for a job here.")
    s.explain(*ROLE)
    s.say("As the sister, ask what he plans to do after he graduates.", "你 畢業 之後 ， 打算 去 邊度 呀 ？",
          "After you graduate, what do you plan to do?")
    s.say("As the student, say it's not decided, but you hope to go to England to study.",
          "而家 重 未 決定 ， 但係 我 希望 可以 去 英國 留學 。",
          "It's still not decided, but I hope to be able to go to England to study.")
    s.say("Say if you don't go abroad, you'll look for a job here.", "如果 唔 去 留學 ， 就 喺 度 搵嘢做 。",
          "If I don't go abroad to study, I'll look for a job here.")
    s.character("希望")
    out.append(s)

    # ---- Session 4: three years ago (Notes 1c-d, 2; Drills 9-12) --------------------------------------------------
    s = Session(c, 18, 4, "Three years ago",
                "Say how long before or after, and talk about before and afterwards.",
                ["Say 'he went to America to study three years ago'.", "Say 'before you leave, please phone me'."],
                ["Number + time + 之前 / 之後: 三年之前 'three years ago'.", "以前 / 以後 'previously / afterwards' before the verb."])
    s.explain("Before, after and at the time.", "Before, after, and at the time.")
    s.explain(*WORDS_FIRST)
    s.build("佢 三 年 之前 去 美國 留學 。", "He went to America to study three years ago.")
    s.build("佢 三 年 之後 去 美國 留學 。", "Three years later, he went to America to study.")
    s.build("佢 嗰陣 去 美國 留學 。", "At that time he went to America to study.")
    s.build("佢 以前 喺 呢度 住 。", "He lived here previously.")
    s.word("以後", "It means afterwards.")
    s.build("佢 以後 喺 呢度 住 。", "He lived here afterwards.")
    s.build("你 走 之前 ， 唔該 你 打電話 畀 我 。", "Before you leave, please phone me.")
    s.build("佢 嚟 咗 香港 之後 ， 打算 買 架 車 。", "After he gets to Hong Kong, he plans to buy a car.")
    s.word("結婚", "It means get married.")
    s.build("我 結婚 嗰陣 ， 我 媽媽 喺 台灣 。", "When I got married, my mother was in Taiwan.")
    s.word("搬屋", "It means move house.")
    s.build("我 搬屋 嗰陣 ， 唔 使 買 嘢 。", "When I move, I won't need to buy anything.")
    s.explain("With a number and a time word, 之前 and 之後 mean 'ago' and 'later': 三年之前, 三年之後. 嗰陣 alone means "
              "'at that time'. 以前 and 以後 go before the verb, or before the subject.",
              "With a number and a time word, before means ago, and after means later.",
              "Previously and afterwards go before the verb.")
    s.listen("你 走 之前 ， 唔該 你 打電話 畀 我 。", "Before you leave, please phone me.")
    s.explain(*ROLE)
    s.say("Say before you leave, please tell me.", "你 走 之前 ， 唔該 你 話 我 知 。", "Before you leave, please tell me.")
    s.say("Say when you were at university, you lived at your relative's house.", "我 讀 大學 嗰陣 ， 喺 親戚 屋企 住 。",
          "When I was at the university, I lived at my relative's house.")
    s.say("Ask: when you were at university, did you live at your relative's house?",
          "你 讀 大學 嗰陣 ， 係 唔 係 喺 親戚 屋企 住 呀 ？", "When you were at the university, did you live at your relative's house?")
    s.say("Say after he got to Hong Kong, he bought a car.", "佢 嚟 咗 香港 之後 ， 買 咗 架 車 。",
          "After he got to Hong Kong, he bought a car.")
    s.character("結婚")
    out.append(s)

    # ---- Session 5: for two years (Notes 3-6; Drills 2-5) ----------------------------------------------------------
    s = Session(c, 18, 5, "For two years",
                "Say how long something lasted, and ask how long.",
                ["Say 'he took two years of English' and 'I played ball for an hour'.", "Ask 'how long have you waited for him?'"],
                ["Verb + 咗 or 過 + time spent; 喇 if it is still going on.", "A time object comes after the time: 打咗一個鐘頭波."])
    s.explain("How long.", "How long.")
    s.explain(*WORDS_FIRST)
    s.build("佢 打算 讀 兩 年 英文 。", "He plans to take two years of English.")
    s.build("佢 讀 咗 兩 年 英文 。", "He took two years of English.")
    s.build("我 學 過 三 年 英文 。", "I studied English for three years (and am not studying it now).")
    s.build("佢 喺 呢度 住 咗 三 年 喇 。", "He has lived here three years.")
    s.build("佢 去 咗 三 個 禮拜 喇 。", "He has been gone for three weeks.")
    s.word("鐘頭", "It means an hour.")
    s.word("波", "It means a ball. Play ball splits around the time spent.")
    s.build("我 打 咗 一 個 鐘頭 波 。", "I played ball for an hour.")
    s.word("字", "On the clock, each one is five minutes.")
    s.build("我 等 咗 佢 兩 個 字 。", "I waited for her for ten minutes.")
    s.build("你 等 咗 佢 幾 個 字 呀 ？", "How many five-minute periods have you waited for him?")
    s.word("冇幾耐", "It means not very long.")
    s.build("佢 嚟 咗 冇幾耐 啫 。", "He's been here for just a short time.")
    s.explain("Time spent comes after the verb: 讀咗兩年英文. With most verb-object phrases the time comes before the object: "
              "打咗一個鐘頭波 'played an hour of ball'. With a person as object, it comes after: 等咗佢兩個字. "
              "過 instead of 咗 means the activity is over.",
              "Time spent comes after the verb.",
              "With most objects, the time comes before the object: played an hour of ball. With a person, it comes after.",
              "The experience suffix, instead of the suffix for done, means the activity is over.")
    s.listen("我 打 咗 一 個 鐘頭 波 。", "I played ball for an hour.")
    s.explain(*ROLE)
    s.say("Ask how long he has been here.", "佢 嚟 咗 幾耐 呀 ？", "How long has he been here?")
    s.say("Say he has been here several years.", "佢 嚟 咗 幾 年 喇 。", "He has been here several years.")
    s.say("Say you waited for him for half an hour.", "我 等 咗 佢 半 個 鐘頭 。", "I waited for him for half an hour.")
    s.say("Say she has been gone for not very long.", "佢 去 咗 冇幾耐 啫 。", "She has been gone for just a little while.")
    s.character("鐘頭")
    out.append(s)

    # ---- Session 6: it's been a year since (Note 7; Drills 1, 5) -----------------------------------------------------
    s = Session(c, 18, 6, "It's been a year",
                "Say how long it has been since something happened, and say where people live now.",
                ["Say 'he's been married for a year'.", "Say 'my children live on the Mainland'."],
                ["Verb + 咗 + object + time: time since.", "大陸 'the Mainland'."])
    s.explain("How long since.", "How long since.")
    s.explain(*WORDS_FIRST)
    s.word("結", "In get married, it is the verb part: married, with the suffix for done between.")
    s.word("婚", "It is the marriage part of get married.")
    s.word("搬", "It means move, as in move house.")
    s.build("佢 結 咗 婚 一 年 。", "He's been married for one year.")
    s.build("佢 搬 咗 屋 兩 年 。", "It's been two years since he moved.")
    s.build("我 架 車 買 咗 三 年 。", "I've had this car for three years.")
    s.build("呢 間 屋 我哋 住 咗 三 個 月 喇 。", "We've lived in this house three months.")
    s.word("大陸", "It means the Mainland of China.")
    s.build("我 嘅 細路哥 住 喺 大陸 。", "My children live on the Mainland.")
    s.word("澳門", "It means Macau.")
    s.build("我 媽媽 住 喺 澳門 。", "My mother lives in Macau.")
    s.build("佢 以前 住 喺 澳門 ， 而家 住 喺 邊度 呀 ？", "She lived in Macau before. Where does she live now?")
    s.explain("With an object, the time since comes after the whole verb phrase: 佢結咗婚一年 'it's been a year since he married'. "
              "A topic first is also common: 呢間屋我哋住咗三個月喇.",
              "With an object, the time since comes after the whole verb phrase: married, one year.",
              "Putting the topic first is also common: this house, we have lived in it three months.")
    s.listen("佢 結 咗 婚 一 年 。", "He's been married for one year.")
    s.explain(*ROLE)
    s.say("Say you've been married three years.", "我 結 咗 婚 三 年 。", "I've been married three years.")
    s.say("Ask how long they have been married.", "你 結 咗 婚 幾耐 呀 ？", "How long have you been married?")
    s.say("They say not very long: only eleven months.", "冇幾耐 ， 淨係 十 一 個 月 啫 。", "Not very long: only eleven months.")
    s.say("Say he lives in Canton.", "佢 住 喺 廣州 。", "He lives in Canton.")
    s.character("大陸")
    out.append(s)

    # ---- Session 7: Say It in Cantonese --------------------------------------------------------------------------
    s = Session(c, 18, 7, "Where did you live before?",
                "Talk about how long, before and after.",
                ["Ask and answer how long someone has lived and studied somewhere.", "Talk about plans after graduation and marriage."],
                ["之前 / 之後 / 嗰陣.", "Verb + 咗 + time."])
    s.explain("Say it in Cantonese (FSI section V). You speak to the person next to you.",
              "Say it in Cantonese. You speak to the person next to you, and they reply.")
    s.say("Ask how long they have lived here.", "你 喺 呢度 住 咗 幾耐 呀 ？", "How long have you lived here?")
    s.say("They say about two years.", "兩 年 左右 。", "About two years.")
    s.say("Ask how much longer they plan to stay.", "你 打算 重 住 幾耐 呀 ？", "How much longer do you plan to stay?")
    s.say("They say they can't say: maybe one year, maybe ten.", "話唔定 ， 或者 一 年 ， 或者 十 年 。",
          "Can't say for sure: maybe one year, maybe ten.")
    s.say("Ask where they lived before they came here.", "你 未 嚟 呢度 之前 喺 邊度 住 呀 ？",
          "Where did you live before you came here?")
    s.say("They say before they came here, they lived in Taiwan.", "我 未 嚟 呢度 之前 ， 喺 台灣 住 。",
          "Before I came here, I lived in Taiwan.")
    s.say("Say you attended university in England: you lived there for three years.", "我 喺 英國 讀 大學 ， 喺 嗰度 住 咗 三 年 。",
          "I attended university in England: I lived there for three years.")
    s.say("They say after they graduate, they plan to go to England to study.", "我 畢業 之後 ， 打算 去 英國 留學 。",
          "After I graduate, I plan to go to England for further study.")
    s.say("Say their car is very nice: when did they get it?", "你 架 車 好 靚 ， 你 幾時 買 㗎 ？",
          "That car of yours is very nice. When did you get it?")
    s.say("They say they bought it after they got to Hong Kong.", "我 嚟 咗 香港 之後 買 嘅 。", "I bought it after I got to Hong Kong.")
    s.say("Ask how long they played ball yesterday.", "你 琴日 打 咗 幾耐 波 呀 ？", "How long did you play ball yesterday?")
    s.say("They say three hours.", "打 咗 三 個 鐘頭 。", "We played for three hours.")
    s.character("畢業")
    out.append(s)
    return out
