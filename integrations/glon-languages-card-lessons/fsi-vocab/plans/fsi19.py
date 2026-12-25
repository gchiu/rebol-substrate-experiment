"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 19: settling in (Vol. 2 pp. 64-92).

Walking from the bus stop to work, a newcomer meets a Hong Kong friend: breakfast,
finding a house, hiring a servant, furnishing, buying a car. The grammar is the
past verb forms by focus (verb-咗 accomplished, verb-過 experienced, verb-好
brought to a good conclusion, verb-到 attained), 未 'not yet' and verb-咗未?
'have you … yet?', 先至 'only then; not until', 喺邊度 + verb + 㗎/嘅 'where was it
bought?', 一定 'certainly', 已經 'already', money (萬, 美金, 港紙).
Source sections: Basic Conversation, Notes 1-6, Drills 1-17, Say It in Cantonese.
"""
CHAPTER = 19
UNIT = {
    "mainUnitId": "main-1", "number": 19, "title": "FSI 19 — Settling in",
    "level": "intermediate", "sourceCourse": "FSI Cantonese Basic Course, Volume 2 (1970)",
    "sourceLessonNumber": 19, "sourcePages": "64-92",
    "description": ("Vocabulary-first conversion of FSI Lesson 19: settling into a new home, past verb forms, "
                    "'not yet', 'only then', where and when things were bought, and money. Covers the Basic "
                    "Conversation, Notes, Drills and Say It in Cantonese."),
}

WORDS = {
    "煮": ("zyu2", "cook", "verb"),
    "結果": ("git3 gwo2", "in the end; finally", "adverb"),
    "晏": ("aan3", "late", "adjective"),
    "晚飯": ("maan5 faan6", "dinner; supper", "noun"),
    "噉": ("gam2", "so; well then; like that", "particle"),
    "耐": ("noi6", "long (time)", "adjective"),
    "早晨": ("zou2 san4", "good morning", "phrase"),
    "早餐": ("zou2 caan1", "breakfast", "noun"),
    "整": ("zing2", "make; fix; repair", "verb"),
    "一齊": ("jat1 cai4", "together", "adverb"),
    "搵到": ("wan2 dou2", "find (search and succeed)", "verb"),
    "先至": ("sin1 zi3", "only then; not until; finally", "adverb", "FSI sìnji (variant ji)."),
    "請到": ("ceng2 dou2", "manage to hire", "verb"),
    "碟": ("dip6", "plate", "noun"),
    "窗簾布": ("coeng1 lim2 bou3", "curtain material", "noun", "FSI chēunglím bou."),
    "傢俬": ("gaa1 si1", "furniture", "noun"),
    "套": ("tou3", "measure word for sets (furniture, dishes)", "classifier"),
    "租": ("zou1", "rent", "verb"),
    "整好": ("zing2 hou2", "fix up; get done properly", "verb"),
    "已經": ("ji5 ging1", "already", "adverb"),
    "一定": ("jat1 ding6", "certainly; definitely", "adverb"),
    "起身": ("hei2 san1", "get up (from bed)", "verb"),
    "萬": ("maan6", "ten thousand", "number"),
    "美金": ("mei5 gam1", "American money; US dollars", "noun"),
    "港紙": ("gong2 zi2", "Hong Kong money", "noun", "FSI góngjí."),
    "枱": ("toi2", "table", "noun"),
    "椅": ("ji2", "chair", "noun"),
    "人工": ("jan4 gung1", "wages", "noun"),
    "煮飯": ("zyu2 faan6", "cook (a meal)", "verb"),
    "報紙": ("bou3 zi2", "newspaper", "noun"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: have you had breakfast? (BC 1-6) ------------------------------------------------------------
    s = Session(c, 19, 1, "Have you had breakfast?",
                "Greet someone in the morning, ask whether they have done something yet, and say you found a house.",
                ["Ask 'have you had breakfast yet?' and answer 'not yet'.", "Say 'last week we finally found one'."],
                ["Verb + 咗 + 未呀? 'have you … yet?'; 未 'not yet'.", "搵到 'found'; 先至 'only then, finally'."])
    s.explain("FSI Lesson 19. On his way to work in the morning, a newcomer meets Mr Lee, a Hong Kong friend.",
              "Lesson nineteen. On his way to work in the morning, a newcomer meets Mr Lee, a Hong Kong friend.")
    s.explain(*WORDS_FIRST)
    s.word("早晨", "It means good morning.")
    s.build("李 先生 ， 早晨 。", "Good morning, Mr Lee.")
    s.word("早餐", "It means breakfast.")
    s.build("食 咗 早餐 未 呀 ？", "Have you had breakfast yet?")
    s.build("未 呀 。", "Not yet.")
    s.word("整", "It means make, or fix.")
    s.build("唔 夠 時間 喺 屋企 整 。", "There wasn't enough time to fix it at home.")
    s.review("啱")
    s.word("一齊", "It means together.")
    s.build("啱 嘞 ， 一齊 啦 ！", "Great! We can eat together!")
    s.build("好 呀 。", "Fine.")
    s.word("耐", "It means long, of time.")
    s.build("聽講 你 搵 屋 ， 搵 咗 好 耐 。", "I hear you've been looking for a house for quite a while.")
    s.word("搵到", "It means found: searched and succeeded.")
    s.build("搵到 未 呀 ？", "Have you found one?")
    s.word("先至", "It means only then, or finally.")
    s.build("搵到 嘞 。 上個 禮拜 先至 搵到 啫 。", "Yeah, we did. Last week we finally found one.")
    s.explain("食咗早餐未呀? asks 'have you … yet?': you expect it to happen. 未 alone answers 'not yet'. "
              "搵到 'found' is search + attain: the effort succeeded. 先至 'only then' shows it took longer than expected.",
              "Eaten breakfast, not yet? asks: have you done it yet? The answer not yet, means you still plan to.",
              "Search and attain means found. Only then shows it took longer than expected.")
    s.listen("食 咗 早餐 未 呀 ？", "Have you had breakfast yet?")
    s.explain(*ROLE)
    s.say("You are the newcomer. Greet Mr Lee and ask if he's had breakfast.", "李 先生 ， 早晨 。 食 咗 早餐 未 呀 ？",
          "Good morning, Mr Lee. Have you had breakfast yet?")
    s.say("As Mr Lee, say not yet: there wasn't time to fix it at home.", "未 呀 。 唔 夠 時間 喺 屋企 整 。",
          "Not yet. There wasn't enough time to fix it at home.")
    s.say("As the newcomer, say great: let's eat together.", "啱 嘞 ， 一齊 啦 ！", "Great! We can eat together!")
    s.say("As Mr Lee, ask if he has found a house yet.", "搵到 屋 未 呀 ？", "Have you found a house yet?")
    s.say("As the newcomer, say yes: last week you finally found one.", "搵到 嘞 。 上個 禮拜 先至 搵到 啫 。",
          "Yeah, we did. Last week we finally found one.")
    s.character("早餐")
    out.append(s)

    # ---- Session 2: we won't move until… (BC 7-12; Note 3) ------------------------------------------------------
    s = Session(c, 19, 2, "Not until we hire a servant",
                "Say when you plan to move, say you won't do something until after something else, and list purchases.",
                ["Say 'we won't move until after we hire a servant'.", "Say 'my wife bought some glasses, plates and curtain material'."],
                ["…之後，先至… 'not until after…'.", "A list with 呀 after each item."])
    s.explain("When will they move?", "When will they move?")
    s.explain(*WORDS_FIRST)
    s.word("噉", "At the start it means so, or well then. At the end of a list, it means that kind of thing.")
    s.build("噉 ， 你 打算 幾時 搬 呢|ne1 ？", "So when do you plan to move?")
    s.review("工人")
    s.word("請到", "It means manage to hire.")
    s.build("等 我哋 請到 工人 之後 ， 先至 搬 。", "We won't move until after we hire a servant.")
    s.build("你 有 冇 買 嘢 呀 ？", "Have you bought things for the house?")
    s.word("碟", "It means a plate.")
    s.word("窗簾布", "It means curtain material.")
    s.build("上個 禮拜 我 太太 買 咗 啲 杯 呀 ， 碟 呀 ， 窗簾布 呀 ， 噉 啫 。",
            "Last week my wife bought some glasses, and plates, and some curtain material: that kind of stuff, that's all.")
    s.word("傢俬", "It means furniture.")
    s.word("套", "It is the measure word for a set.")
    s.word("租", "It means rent.")
    s.build("佢 重 租 咗 套 傢俬 添 噃 。", "She also rented a set of furniture, too.")
    s.explain("先至 after a 之後 clause means 'not until then': 請到工人之後，先至搬 'only after we hire a servant will we move'. "
              "In a list, put 呀 after each item; 噉 at the end means 'that kind of thing'.",
              "Only then, after an after clause, means: not until then.",
              "In a list, put this particle after each item.")
    s.listen("等 我哋 請到 工人 之後 ， 先至 搬 。", "We won't move until after we hire a servant.")
    s.explain(*ROLE)
    s.say("As Mr Lee, ask when he plans to move.", "噉 ， 你 打算 幾時 搬 呢|ne1 ？", "So when do you plan to move?")
    s.say("As the newcomer, say you won't move until after you hire a servant.", "等 我哋 請到 工人 之後 ， 先至 搬 。",
          "We won't move until after we hire a servant.")
    s.say("As Mr Lee, ask if he has bought things.", "你 有 冇 買 嘢 呀 ？", "Have you bought things?")
    s.say("As the newcomer, say your wife rented a set of furniture.", "我 太太 租 咗 套 傢俬 。", "My wife rented a set of furniture.")
    s.character("傢俬")
    out.append(s)

    # ---- Session 3: everything fixed up? (BC 13-20; Notes 1a, 6) --------------------------------------------------
    s = Session(c, 19, 3, "All fixed up",
                "Say something is already done, invite someone round, and talk about buying a car.",
                ["Say 'it's already all fixed up; come and visit when you have time'.", "Say 'I haven't got round to buying one yet'."],
                ["Verb + 好 'done properly'; 已經 'already'.", "一定 'certainly'."])
    s.explain("Is the new house ready?", "Is the new house ready?")
    s.explain(*WORDS_FIRST)
    s.word("整好", "It means fixed up, done properly.")
    s.build("啲 嘢 整好 晒 未 呀 ？", "Is everything fixed up by now?")
    s.word("已經", "It means already.")
    s.build("已經 整好 晒 嘞 。", "Yes, it's already all fixed up.")
    s.build("得閒 請 嚟 坐 吓 啦 。", "When you have time, please come and visit.")
    s.word("一定", "It means certainly.")
    s.build("噉 ， 你 喺 香港 一定 要 買 車 㗎 。", "Say, in Hong Kong you'll definitely want to buy a car.")
    s.build("買 咗 未 呀 ？", "Have you bought one yet?")
    s.build("我 未 買 到|dou2 噃 。", "I haven't gotten around to buying one yet.")
    s.build("你 架 車 喺 邊度 買 㗎 ？", "Where was yours bought?")
    s.build("我 或者 去 嗰度 睇 吓 啦 。", "Maybe I'll go there and have a look.")
    s.explain("The verb suffix shows the focus: 買咗 'bought' (done), 去過 'have been' (experienced), 整好 'fixed up' "
              "(done properly), 搵到 'found' (attained). 未 + verb means 'not yet': 未買到 'haven't managed to buy yet'.",
              "The verb suffix shows the focus: done, experienced, done properly, or attained.",
              "Not yet, plus a verb, means it hasn't happened yet, but you still expect it to.")
    s.listen("已經 整好 晒 嘞 。", "Yes, it's already all fixed up.")
    s.explain(*ROLE)
    s.say("As Mr Lee, ask if everything is fixed up.", "啲 嘢 整好 晒 未 呀 ？", "Is everything fixed up by now?")
    s.say("As the newcomer, say it's all fixed: come and visit when you have time.", "已經 整好 晒 嘞 。 得閒 請 嚟 坐 吓 啦 。",
          "It's already all fixed up. When you have time, please come and visit.")
    s.say("As Mr Lee, say in Hong Kong he'll definitely want a car: has he bought one?",
          "噉 ， 你 喺 香港 一定 要 買 車 㗎 。 買 咗 未 呀 ？",
          "Say, in Hong Kong you'll definitely want to buy a car. Have you bought one yet?")
    s.say("As the newcomer, say not yet; ask where Mr Lee's was bought.", "我 未 買 到|dou2 噃 。 你 架 車 喺 邊度 買 㗎 ？",
          "I haven't gotten around to buying one yet. Where was yours bought?")
    s.character("已經")
    out.append(s)

    # ---- Session 4: have you … yet? (Notes 1b-c, 2; Drills 5, 7, 8) ------------------------------------------------
    s = Session(c, 19, 4, "Not yet",
                "Ask whether something has happened yet, and answer 'not yet: maybe tomorrow'.",
                ["Ask 'has he moved yet?' and answer 'not yet; maybe tomorrow'.", "Say 'he won't have come back by tomorrow'."],
                ["有冇 + verb? asks without assuming; verb + 咗 + 未? assumes it will happen.", "Future time + 未 + verb: won't have … by then."])
    s.explain("Yet, and not yet.", "Yet, and not yet.")
    s.explain(*WORDS_FIRST)
    s.review("新")
    s.build("你 有 冇 買 新 車 呀 ？", "Have you bought a new car? (I don't know you plan to.)")
    s.build("你 買 咗 架 新 車 未 呀 ？", "Have you bought the new car yet? (I know you plan to.)")
    s.build("佢 搬 咗 屋 未 呀 ？", "Has he moved house yet?")
    s.build("未 。 或者 聽日 啦 。", "Not yet. Maybe tomorrow.")
    s.build("佢 嚟 咗 未 呀 ？", "Has he come yet?")
    s.word("起身", "It means get up from bed.")
    s.build("佢 起身 咗 未 呀 ？", "Has he got up yet?")
    s.build("未 。 或者 九 點 半 啦 。", "Not yet. Maybe half past nine.")
    s.build("佢 聽日 未 返嚟 。", "He won't have come back by tomorrow.")
    s.build("佢 聽日 返 咗 嚟 未 呀 ？", "Will he have come back by tomorrow?")
    s.explain("有冇 + verb? asks without assuming anything. Verb + 咗 + 未? shows you know it is planned. "
              "With a future time word, 未 means 'won't have … by then'.",
              "Have or not have, plus a verb, asks without assuming anything.",
              "The verb, the suffix for done, and not yet, shows you know it is planned.")
    s.listen("佢 搬 咗 屋 未 呀 ？", "Has he moved house yet?")
    s.explain(*ROLE)
    s.word("晚飯", "It means dinner.")
    s.say("Ask if he has eaten dinner yet.", "佢 食 咗 晚飯 未 呀 ？", "Has he had dinner yet?")
    s.say("Say not yet: maybe at seven.", "未 。 或者 七 點 鐘 啦 。", "Not yet. Maybe at seven o'clock.")
    s.say("Ask if your wife has found a servant yet.", "你 太太 搵到 工人 未 呀 ？", "Has your wife found a servant yet?")
    s.say("Say not yet: maybe next week.", "未 。 或者 下個 禮拜 啦 。", "Not yet. Maybe next week.")
    s.character("新")
    out.append(s)

    # ---- Session 5: where was it bought? (Note 5; Drills 14, 16) ----------------------------------------------------
    s = Session(c, 19, 5, "Where was it bought?",
                "Ask where, when and from whom something was bought or made, and answer.",
                ["Ask 'where did you buy this lighter?' and answer 'in Japan'.", "Ask 'who did you rent your car from?'"],
                ["Object first, then 喺邊度 / 幾時 / 同邊個 + verb + 㗎?", "Answer with … + verb + 嘅."])
    s.explain("When the point is where, when or from whom, put the thing first and end with 㗎 or 嘅.",
              "When the point is where, when or from whom, put the thing first and end with a particle.")
    s.build("呢 個 火機 喺 邊度 買 㗎 ？", "Where did you buy this lighter?")
    s.build("呢 個 火機 喺 日本 買 嘅 。", "I bought this lighter in Japan.")
    s.build("呢 個 火機 幾時 買 㗎 ？", "When did you buy this lighter?")
    s.build("上個 禮拜 一 買 嘅 。", "I bought it last Monday.")
    s.build("你 架 車 同 邊個 租 㗎 ？", "Who did you rent your car from?")
    s.build("我 喺 永安公司 買 咗 啲 杯 。", "I bought some glasses at Wing On Company.")
    s.build("啲 杯 喺 永安公司 買 嘅 。", "These glasses were bought at Wing On Company.")
    s.word("枱", "It means a table.")
    s.word("椅", "It means a chair.")
    s.build("你 張 椅 喺 邊度 整 㗎 ？", "Where was your chair made?")
    s.explain("呢個火機喺邊度買㗎? stresses where. To stress what you bought, say it the plain way: 我喺永安公司買咗啲杯.",
              "Where was this lighter bought? stresses where.",
              "To stress what you bought, say it the plain way: at Wing On, I bought some glasses.")
    s.listen("呢 個 火機 喺 邊度 買 㗎 ？", "Where did you buy this lighter?")
    s.explain(*ROLE)
    s.say("Ask where they bought their furniture.", "你 套 傢俬 喺 邊度 買 㗎 ？", "Where did you buy your furniture?")
    s.say("Say it was bought in Hong Kong.", "喺 香港 買 嘅 。", "It was bought in Hong Kong.")
    s.say("Ask where your table was made.", "你 張 枱 喺 邊度 整 㗎 ？", "Where was your table made?")
    s.say("Say this kind of shoe is made in England.", "呢 種 鞋 喺 英國 整 嘅 。", "This kind of shoe is made in England.")
    s.character("枱")
    out.append(s)

    # ---- Session 6: money (Notes 1a; Drills 12, 13, 15) -------------------------------------------------------------
    s = Session(c, 19, 6, "Dollars and pounds",
                "Say large sums, change money, and say how long something took.",
                ["Say 'we wanted to sell the car for fifteen thousand, but sold it for twelve thousand'.",
                 "Say 'one US dollar is about six Hong Kong dollars'."],
                ["萬 'ten thousand': 一萬五千.", "美金, 港紙; verb + 咗 + time."])
    s.explain("Money, and how long things took.", "Money, and how long things took.")
    s.explain(*WORDS_FIRST)
    s.word("萬", "It means ten thousand.")
    s.build("一 萬 五 千 蚊", "fifteen thousand dollars")
    s.word("結果", "It means in the end.")
    s.build("呢 架 車 要 賣 一 萬 五 千 蚊 ， 結果 賣 咗 一 萬 二 千 蚊 。",
            "We wanted to sell this car for $15,000, but finally sold it for $12,000.")
    s.word("美金", "It means American money.")
    s.word("港紙", "It means Hong Kong money.")
    s.build("一 蚊 美金 換 到 六 蚊 港紙 左右 。", "One US dollar can be exchanged for about six Hong Kong dollars.")
    s.build("兩 蚊 美金 換 到 幾 多 錢 港紙 呀 ？", "How much Hong Kong money can you get for two US dollars?")
    s.word("人工", "It means wages.")
    s.build("佢 搵 工人 ， 搵 咗 好 耐 。", "He looked for a servant for a long time.")
    s.word("煮飯", "It means cook a meal.")
    s.word("煮", "It means cook.")
    s.build("佢 煮飯 ， 煮 咗 半 個 鐘頭 。", "She cooked for half an hour.")
    s.explain("Large numbers go by ten thousands: 一萬五千 'fifteen thousand'. 結果 'in the end'. When an object comes first, "
              "repeat the verb with 咗 and the time: 搵工人，搵咗好耐.",
              "Large numbers go by ten thousands: one ten thousand, five thousand.",
              "With an object, repeat the verb, then the time: looked for a servant, looked a long time.")
    s.listen("一 蚊 美金 換 到 六 蚊 港紙 左右 。", "One US dollar can be exchanged for about six Hong Kong dollars.")
    s.explain(*ROLE)
    s.say("Say ten US dollars is about sixty Hong Kong dollars.", "十 蚊 美金 換 到 六 十 蚊 港紙 左右 。",
          "Ten US dollars is about sixty Hong Kong dollars.")
    s.say("Say his wages are twenty thousand.", "佢 嘅 人工 兩 萬 蚊 。", "His wages are twenty thousand dollars.")
    s.say("Say he looked for a house for several months.", "佢 搵 屋 ， 搵 咗 幾 個 月 。", "He looked for a house for several months.")
    s.say("Say you moved, and it took several hours.", "我 搬 屋 ， 搬 咗 幾 個 鐘頭 。", "I moved house, and it took several hours.")
    s.character("萬")
    out.append(s)

    # ---- Session 7: Say It in Cantonese -------------------------------------------------------------------------------
    s = Session(c, 19, 7, "Settling in",
                "Talk about a new home, things you've bought, and what's done and not yet done.",
                ["Ask and answer 'have you … yet?'", "Ask where things were bought."],
                ["Verb + 咗 + 未?; 未.", "喺邊度 + verb + 㗎?"])
    s.explain("Say it in Cantonese (FSI section V). You speak to the person next to you.",
              "Say it in Cantonese. You speak to the person next to you, and they reply.")
    s.word("報紙", "It means a newspaper.")
    s.say("Ask if they have read today's newspaper yet.", "你 睇 咗 今日 嘅 報紙 未 呀 ？", "Have you read today's newspaper yet?")
    s.word("晏", "It means late.")
    s.say("They say not yet: they got up late.", "未 呀 。 我 好 晏 先至 起身 。", "Not yet. I got up very late.")
    s.say("Ask if they have found a house yet.", "你 搵到 屋 未 呀 ？", "Have you found a house yet?")
    s.say("They say yes: last week they finally found one.", "搵到 嘞 。 上個 禮拜 先至 搵到 。", "Yes. Last week we finally found one.")
    s.say("Ask when they plan to move.", "你 打算 幾時 搬 呀 ？", "When do you plan to move?")
    s.say("They say not until they've bought furniture.", "買 咗 傢俬 之後 ， 先至 搬 。", "Not until we've bought furniture.")
    s.say("Ask where they bought their tea set.", "你 套 杯 碟 喺 邊度 買 㗎 ？", "Where did you buy your tea set?")
    s.say("They say at Wing On Company.", "喺 永安公司 買 嘅 。", "At Wing On Company.")
    s.say("Ask if their servant can cook.", "你 個 工人 識 唔 識 煮飯 呀 ？", "Can your servant cook?")
    s.say("They say yes, and the wages aren't dear.", "識 ， 人工 都 唔 貴 。", "Yes, and the wages aren't expensive.")
    s.character("報紙")
    out.append(s)
    return out
