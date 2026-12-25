"""FSI Cantonese Basic Course, Volume 2 (1970), Lesson 23: hotel laundry and a wake-up call (Vol. 2 pp. 170-194).

A tourist in a Hong Kong hotel rings for the roomboy: clothes to wash, a spot that may
not come out, trousers to press, a list, and a wake-up call. The grammar is
verb + 得 + result 'can … so that' (洗得乾淨, 洗唔乾淨, 整得好), 唔 + verb-得 + 切
'(not) in time', verb + 咗 in requests ('get it done'), 好似 'it seems', times of day
(朝早, 晏晝, 下晝, 夜晚, 今朝, 琴晚, 聽朝, 後日, 前日), and 早 / 晏 / 夜 'early, late'.
Source sections: Basic Conversation, Notes A and B1-5, Drills, Say It in Cantonese.
"""
CHAPTER = 23
UNIT = {
    "mainUnitId": "main-1", "number": 23, "title": "FSI 23 — Hotel laundry and a wake-up call",
    "level": "intermediate", "sourceCourse": "FSI Cantonese Basic Course, Volume 2 (1970)",
    "sourceLessonNumber": 23, "sourcePages": "170-194",
    "description": ("Vocabulary-first conversion of FSI Lesson 23: asking hotel staff for laundry, pressing and a "
                    "wake-up call, whether something can be done, getting things done, and the times of day. Covers "
                    "the Basic Conversation, Notes, Drills and Say It in Cantonese."),
}

WORDS = {
    "夜晚": ("je6 maan5", "night; at night", "noun"),
    "完": ("jyun4", "finish (after a verb)", "verb"),
    "朝朝": ("ziu1 ziu1", "every morning", "adverb"),
    "聽晚": ("ting1 maan5", "tomorrow night", "noun"),
    "擔心": ("daam1 sam1", "worry", "verb"),
    "諗": ("nam2", "think", "verb"),
    "侍仔": ("si6 zai2", "roomboy; waiter (in a hotel)", "noun", "FSI sihjái."),
    "吩咐": ("fan1 fu3", "instructions; to instruct", "noun", "FSI fanfu."),
    "洗": ("sai2", "wash", "verb"),
    "衫": ("saam1", "clothes", "noun"),
    "後日": ("hau6 jat6", "the day after tomorrow", "noun"),
    "朝早": ("ziu1 zou2", "morning", "noun"),
    "切": ("cit3", "in time (after verb + 得)", "particle", "FSI -chit: 洗得切 'able to wash in time'."),
    "下晝": ("haa6 zau3", "afternoon", "noun"),
    "拎返嚟": ("ning1 faan1 lai4", "bring back", "verb"),
    "印": ("jan3", "spot; mark; stain", "noun", "FSI yan."),
    "乾淨": ("gon1 zeng6", "clean", "adjective"),
    "好似": ("hou2 ci5", "it seems; it looks like", "adverb"),
    "熨": ("tong3", "iron; press", "verb", "FSI tong (燙); 熨 is the common character. Tutor to confirm."),
    "單": ("daan1", "list; bill", "noun"),
    "瞓覺": ("fan3 gaau3", "sleep; go to bed", "verb"),
    "叫醒": ("giu3 seng2", "wake (someone) up", "verb"),
    "聽朝": ("ting1 ziu1", "tomorrow morning", "noun"),
    "早": ("zou2", "early", "adjective"),
    "毛巾": ("mou4 gan1", "towel", "noun"),
    "番梘": ("faan1 gaan2", "soap", "noun"),
    "舊": ("gau6", "measure word for a lump (of soap)", "classifier", "FSI gauh."),
    "掛": ("gwaa3", "hang", "verb"),
    "今朝": ("gam1 ziu1", "this morning", "noun"),
    "今晚": ("gam1 maan5", "tonight", "noun"),
    "琴晚": ("kam4 maan5", "last night", "noun"),
    "晚晚": ("maan5 maan5", "every evening", "adverb"),
    "前日": ("cin4 jat6", "the day before yesterday", "noun"),
    "夜": ("je6", "late (in the evening)", "adjective"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)
DAK = "得|dak1"


def sessions(c, Session):
    out = []

    # ---- Session 1: clothes to be washed (BC 1-6) -------------------------------------------------------------------------
    s = Session(c, 23, 1, "Clothes to be washed",
                "Ask hotel staff for laundry, say when you're leaving, and ask if it can be done in time.",
                ["Say 'I have some clothes to be washed; I'm leaving the day after tomorrow in the morning'.",
                 "Ask 'will you be able to get them washed in time?'"],
                ["Verb + 得 + 切 'in time'; 唔 + verb + 得切?", "後日朝早 'the day after tomorrow, in the morning'."])
    s.explain("FSI Lesson 23. A tourist in a Hong Kong hotel has rung for the roomboy.",
              "Lesson twenty-three. A tourist in a Hong Kong hotel has rung for the roomboy.")
    s.explain(*WORDS_FIRST)
    s.word("侍仔", "It means a roomboy in a hotel.")
    s.word("吩咐", "It means instructions.")
    s.build("先生 有 咩嘢 吩咐 呀 ？", "Yes sir: you called?")
    s.word("衫", "It means clothes.")
    s.word("洗", "It means wash.")
    s.build("我 有 啲 衫 要 洗 嘅 。", "I have some clothes to be washed.")
    s.build("好 ， 畀 我 就 得 嘞 。", "Fine: give them to me and they'll be done.")
    s.word("後日", "It means the day after tomorrow.")
    s.word("朝早", "It means morning.")
    s.build("我 後日 朝早 要 走 嘞 。", "I'm leaving the day after tomorrow in the morning.")
    s.word("切", "After a verb and the particle for able to, it means in time.")
    s.build("洗 唔 洗 " + DAK + " 切 呢|ne1 ？", "Will you be able to get them washed in time?")
    s.build("得 嘅 。", "Yes indeed.")
    s.word("下晝", "It means afternoon.")
    s.word("拎返嚟", "It means bring back.")
    s.build("聽日 下晝 一定 拎返嚟 畀 你 。", "We'll bring it back to you tomorrow afternoon without fail.")
    s.explain("先生有咩嘢吩咐呀? 'what instructions does the gentleman have?' is how staff answer a call. Verb + 得 + 切 means "
              "'able to … in time': 洗得切 'can wash in time'; 洗唔洗得切? 'can you get it washed in time?'",
              "What instructions does the gentleman have? is how staff answer a call.",
              "Wash, able to, in time, means it can be washed in time.")
    s.listen("我 後日 朝早 要 走 嘞 。", "I'm leaving the day after tomorrow in the morning.")
    s.explain(*ROLE)
    s.say("You are the roomboy. Answer the call.", "先生 有 咩嘢 吩咐 呀 ？", "Yes sir: you called?")
    s.say("You are the tourist. Say you have some clothes to be washed.", "我 有 啲 衫 要 洗 嘅 。", "I have some clothes to be washed.")
    s.say("As the roomboy, say fine, give them to me.", "好 ， 畀 我 就 得 嘞 。", "Fine: give them to me and they'll be done.")
    s.say("As the tourist, say you're leaving the day after tomorrow in the morning: can they be washed in time?",
          "我 後日 朝早 要 走 嘞 。 洗 唔 洗 " + DAK + " 切 呢|ne1 ？",
          "I'm leaving the day after tomorrow in the morning. Will you be able to get them washed in time?")
    s.say("As the roomboy, say yes: we'll bring them back tomorrow afternoon without fail.",
          "得 嘅 。 聽日 下晝 一定 拎返嚟 畀 你 。", "Yes indeed. We'll bring it back to you tomorrow afternoon without fail.")
    s.character("洗")
    out.append(s)

    # ---- Session 2: can it be cleaned? (BC 7-10; Note B1) -------------------------------------------------------------------
    s = Session(c, 23, 2, "Can it be cleaned?",
                "Point out a spot, ask whether it can be cleaned, and reply 'we'll try'.",
                ["Say 'there's a spot here: I wonder whether you can get it clean?'", "Say 'it looks like it can't be done, but we'll give it a try'."],
                ["Verb + 得 + result: 洗得乾淨; 洗唔乾淨.", "好似 'it seems'; 試吓 'try'."])
    s.explain("The tourist points out a spot on one of the garments.", "The tourist points out a spot on one of the garments.")
    s.explain(*WORDS_FIRST)
    s.build("噉 ， 唔該 你 同 我 拎 出去 啦 。", "In that case, please take them away for me.")
    s.word("印", "It means a spot, or stain.")
    s.build("呢度 有 個 印 。", "There's a spot here.")
    s.word("乾淨", "It means clean.")
    s.build("唔知 洗 唔 洗 " + DAK + " 乾淨 呢|ne1 ？", "I wonder whether you can get it clean?")
    s.word("好似", "It means it seems.")
    s.build("好似 唔 得 噃 。", "It looks like it can't be done.")
    s.build("試 吓 啦 ！", "But we'll give it a try.")
    s.word("諗", "It means think.")
    s.build("我 諗 呢 啲 嘢 洗 " + DAK + " 乾淨 。", "I think this stuff can be cleaned.")
    s.build("我 諗 呢 啲 嘢 洗 唔 乾淨 。", "I don't think this stuff can be cleaned.")
    s.build("你 架 車 整 " + DAK + " 好 。", "Your car can be fixed.")
    s.build("架 車 太 舊 ， 整 唔 好 。", "The car is too old: it can't be fixed.")
    s.explain("Verb + 得 + result means it can be done with that result: 洗得乾淨 'can be washed clean', 整得好 'can be fixed'. "
              "The negative drops 得: 洗唔乾淨 'can't be washed clean'.",
              "A verb, the particle, and a result, means it can be done with that result: can be washed clean.",
              "The negative drops the particle: wash, not, clean, means it can't be washed clean.")
    s.listen("唔知 洗 唔 洗 " + DAK + " 乾淨 呢|ne1 ？", "I wonder whether you can get it clean?")
    s.explain(*ROLE)
    s.say("As the tourist, say there's a spot here: you wonder if it can be cleaned.",
          "呢度 有 個 印 。 唔知 洗 唔 洗 " + DAK + " 乾淨 呢|ne1 ？",
          "There's a spot here. I wonder whether you can get it clean?")
    s.say("As the roomboy, say it looks like it can't be done, but we'll give it a try.", "好似 唔 得 噃 。 試 吓 啦 ！",
          "It looks like it can't be done. But we'll give it a try.")
    s.word("擔心", "It means worry.")
    s.say("Say don't worry: your car can be fixed.", "唔 使 擔心 ， 你 架 車 整 " + DAK + " 好 。", "Don't worry: your car can be fixed.")
    s.say("Ask if it can be fixed by tomorrow.", "聽日 整 唔 整 " + DAK + " 好 呀 ？", "Can you get it fixed by tomorrow?")
    s.character("乾淨")
    out.append(s)

    # ---- Session 3: please press these trousers (BC 11-16; Note B3) -----------------------------------------------------------
    s = Session(c, 23, 3, "Please press these trousers",
                "Ask for something to be done for you, offer a list, and ask for a wake-up call.",
                ["Say 'please get these trousers pressed for me'.", "Say 'please wake me up tomorrow morning at 7:30'."],
                ["唔該 你 同 我 + verb + 咗 + object: 'get it done for me'.", "叫醒 'wake up'; 聽朝 'tomorrow morning'."])
    s.explain("One more thing.", "One more thing.")
    s.explain(*WORDS_FIRST)
    s.word("熨", "It means iron, or press.")
    s.build("呀 ， 重 有 ！ 唔該 你 同 我 熨 咗 呢 條 褲 啦 。", "Oh, there's something else! Please get these trousers pressed for me.")
    s.build("好 呀 。", "Yes, sir.")
    s.word("單", "It means a list.")
    s.build("等 我 寫 返 張 單 畀 你 啦 。", "I'll write you a list.")
    s.build("重 有 咩嘢 吩咐 呀 ？", "Anything else, sir?")
    s.word("瞓覺", "It means sleep, go to bed.")
    s.build("我 而家 瞓覺 嘞 。", "I'm going to bed now.")
    s.word("聽朝", "It means tomorrow morning.")
    s.word("叫醒", "It means wake someone up.")
    s.build("唔該 你 聽朝 七 點 半 叫醒 我 啦 。", "Please wake me up tomorrow morning at 7:30.")
    s.word("早", "It means early.")
    s.build("我 要 早 啲 出街 。", "I want to go out a little early.")
    s.explain("唔該你同我熨咗條褲 'please get the trousers pressed for me': 咗 in a request means 'get it done', by you or by "
              "someone else. 早啲 'a little earlier than usual'.",
              "Please, for me, press, done, these trousers: the suffix for done in a request means get it done.",
              "Early, a little, means earlier than usual.")
    s.listen("唔該 你 聽朝 七 點 半 叫醒 我 啦 。", "Please wake me up tomorrow morning at 7:30.")
    s.explain(*ROLE)
    s.say("As the tourist, say oh, something else: please get these trousers pressed.",
          "呀 ， 重 有 ！ 唔該 你 同 我 熨 咗 呢 條 褲 啦 。", "Oh, there's something else! Please get these trousers pressed for me.")
    s.say("As the roomboy, say yes sir: anything else?", "好 呀 。 重 有 咩嘢 吩咐 呀 ？", "Yes, sir. Anything else?")
    s.say("As the tourist, say you're going to bed: please wake you at 7:30 tomorrow.",
          "我 而家 瞓覺 嘞 。 唔該 你 聽朝 七 點 半 叫醒 我 啦 。",
          "I'm going to bed now. Please wake me up tomorrow morning at 7:30.")
    s.say("Say you want to go out a little early.", "我 要 早 啲 出街 。", "I want to go out a little early.")
    s.character("早")
    out.append(s)

    # ---- Session 4: towels and soap (Drills; Say It 10-14) ----------------------------------------------------------------------
    s = Session(c, 23, 4, "Another towel",
                "Ask for things in a hotel room and say something has just been done.",
                ["Say 'would you please bring another towel and a bar of soap'.", "Ask 'have you hung up the clothes?' and answer 'in just a minute'."],
                ["多 + measure + noun 'another'.", "掛好 'hung up properly'."])
    s.explain("Asking for things.", "Asking for things.")
    s.explain(*WORDS_FIRST)
    s.word("毛巾", "It means a towel.")
    s.word("番梘", "It means soap.")
    s.word("舊", "It is also the measure word for a lump, like a bar of soap.", new_meaning=True)
    s.build("唔該 你 拎 多 條 毛巾 同 一 舊 番梘 嚟 啦 。", "Would you please bring another towel and a bar of soap.")
    s.word("掛", "It means hang.")
    s.build("你 掛 好 啲 衫 未 呀 ？", "Have you hung up the clothes?")
    s.review("一陣")
    s.build("未 ， 一陣 先 。", "Not yet: in just a minute!")
    s.build("廁所 有 冇 紙 呀 ？", "Is there any toilet paper in the toilet?")
    s.build("有 ， 我 啱啱 拎 咗 啲 入去 。", "There is: I just brought some in.")
    s.build("先生 重 有 冇 吩咐 呀 ？", "Does the gentleman have any further instructions?")
    s.explain("多 before a measure means 'another, one more': 多條毛巾 'another towel'. 掛好 'hang up properly' uses 好 as the "
              "result. 一陣先 'in a moment'.",
              "More, before a measure word, means another, one more.",
              "Hang, well, means hung up properly. In a moment, first.")
    s.listen("唔該 你 拎 多 條 毛巾 同 一 舊 番梘 嚟 啦 。", "Would you please bring another towel and a bar of soap.")
    s.explain(*ROLE)
    s.say("Ask for another towel and a bar of soap.", "唔該 你 拎 多 條 毛巾 同 一 舊 番梘 嚟 啦 。",
          "Would you please bring another towel and a bar of soap.")
    s.say("Ask if they've hung up the clothes.", "你 掛 好 啲 衫 未 呀 ？", "Have you hung up the clothes?")
    s.say("They say not yet: in just a minute.", "未 ， 一陣 先 。", "Not yet: in just a minute!")
    s.say("Ask if they can get it fixed by tomorrow.", "聽日 整 唔 整 " + DAK + " 好 呀 ？", "Can you get it fixed by tomorrow?")
    s.say("They say not by tomorrow: it'll be the day after.", "聽日 整 唔 好 ， 要 後日 先至 得 。",
          "Can't get it fixed by tomorrow: it'll be the day after tomorrow.")
    s.character("毛巾")
    out.append(s)

    # ---- Session 5: morning, noon and night (Notes B4-5) -------------------------------------------------------------------------
    s = Session(c, 23, 5, "This morning, last night",
                "Name the parts of the day for yesterday, today and tomorrow.",
                ["Say 'this morning', 'tonight', 'last night' and 'tomorrow morning'.", "Say 'we ate very late last night'."],
                ["今 / 琴 / 聽 + 朝 / 晚: today, yesterday, tomorrow.", "早 / 晏 / 夜 'early, late in the day, late at night'."])
    s.explain("Morning, afternoon and night.", "Morning, afternoon and night.")
    s.explain(*WORDS_FIRST)
    s.word("今朝", "It means this morning.")
    s.word("今晚", "It means tonight.")
    s.word("琴晚", "It means last night.")
    s.build("今朝 、 今日 下晝 、 今晚", "this morning, this afternoon, tonight")
    s.build("琴日 朝早 、 琴日 下晝 、 琴晚", "yesterday morning, yesterday afternoon, last night")
    s.word("聽晚", "It means tomorrow night.")
    s.build("聽朝 、 聽日 下晝 、 聽晚", "tomorrow morning, tomorrow afternoon, tomorrow night")
    s.word("前日", "It means the day before yesterday.")
    s.build("佢 係 唔 係 前日 到 㗎 ？", "Did he arrive the day before yesterday?")
    s.build("唔 係 ， 佢 琴日 朝早 到 嘅 。", "No, he arrived yesterday morning.")
    s.word("夜", "In the evening, it means late.")
    s.build("我哋 琴晚 好 夜 先至 食飯 。", "We ate very late last night.")
    s.build("我哋 今晚 好 早 食飯 。", "We're going to eat very early this evening.")
    s.build("我哋 今晚 想 早 啲 食飯 。", "We'd like dinner a little early tonight.")
    s.explain("今 'this', 琴 'last' and 聽 'next' go with 日 'day', 朝 'morning' and 晚 'night': 今朝, 琴晚, 聽朝. 夜 is late in "
              "the evening; 晏 is late in the day; 遲 is late for an appointment.",
              "This, last and next go with day, morning and night: this morning, last night, tomorrow morning.",
              "One word means late in the evening; another, late in the day; another, late for an appointment.")
    s.listen("我哋 琴晚 好 夜 先至 食飯 。", "We ate very late last night.")
    s.explain(*ROLE)
    s.say("Ask what time they want dinner tonight.", "你 今晚 想 幾 點 鐘 食飯 呀 ？", "What time do you want dinner tonight?")
    s.say("They say tonight we're going to the movies, so we'd like to eat a bit early.",
          "我哋 今晚 去 睇戲 ， 所以 想 早 啲 食飯 。", "Tonight we're going to the movies, so we'd like to eat a bit early.")
    s.say("Say it was very late last night before you went to bed.", "我 琴晚 好 夜 先至 瞓覺 。", "It was very late last night before I went to bed.")
    s.say("They say they went to bed late too.", "我 都 好 夜 先至 瞓覺 。", "I went to bed late too.")
    s.character("今朝")
    out.append(s)

    # ---- Session 6: every morning, every evening (Drills; Say It 6-8, 13, 15) -------------------------------------------------------
    s = Session(c, 23, 6, "Every evening after dinner",
                "Say what you do every morning or evening, and apologise for being late.",
                ["Say 'I get up every morning at 7:30'.", "Say 'please excuse my late arrival: I got up late this morning'."],
                ["朝朝 / 晚晚 + 都 'every morning / evening'.", "遲 'late for an appointment'."])
    s.explain("Every day.", "Every day.")
    s.explain(*WORDS_FIRST)
    s.word("朝朝", "It means every morning.")
    s.build("我 朝朝 七 點 半 起身 。", "I get up every morning at 7:30.")
    s.word("晚晚", "It means every evening.")
    s.word("完", "After a verb, it means finished.")
    s.build("我 晚晚 食 完 飯 都 學 廣東話 。", "Every evening after dinner I study Cantonese.")
    s.build("你 好 勤力 噃 ！", "You're very industrious!")
    s.build("對唔住 ， 我 遲 咗 。 我 今朝 好 晏 先至 起身 。", "Please excuse my late arrival: I got up late this morning.")
    s.build("唔 緊要 。 我 都 係 啱啱 到 。", "That's all right. I've just arrived.")
    s.word("夜晚", "It means night.")
    s.build("你 朝早 讀 書 ， 定係 夜晚 讀 書 呀 ？", "Do you study in the morning or at night?")
    s.build("我 朝早 讀 ， 夜晚 都 讀 。", "I study in the morning and at night too.")
    s.build("我哋 晚晚 都 好 早 瞓覺 。", "We go to bed quite early every night.")
    s.build("我哋 比較 夜 瞓覺 。", "We go to bed comparatively late.")
    s.explain("A doubled time word means 'every', with 都 before the verb: 朝朝都, 晚晚都. 遲咗 'I'm late'. 食完飯 'after eating'.",
              "A doubled time word means every, with also before the verb.",
              "Late, done, means I am late.")
    s.listen("對唔住 ， 我 遲 咗 。 我 今朝 好 晏 先至 起身 。", "Please excuse my late arrival: I got up late this morning.")
    s.explain(*ROLE)
    s.say("Say you get up every morning at 6:30.", "我 朝朝 六 點 半 起身 。", "I get up every morning at 6:30.")
    s.say("Say every evening after dinner you study Cantonese.", "我 晚晚 食 完 飯 都 學 廣東話 。",
          "Every evening after dinner I study Cantonese.")
    s.say("Say sorry you're late: you got up late this morning.", "對唔住 ， 我 遲 咗 。 我 今朝 好 晏 先至 起身 。",
          "Please excuse my late arrival: I got up late this morning.")
    s.say("They say that's all right: they've just arrived.", "唔 緊要 。 我 都 係 啱啱 到 。", "That's all right. I've just arrived.")
    s.character("晚晚")
    out.append(s)

    # ---- Session 7: Say It in Cantonese ----------------------------------------------------------------------------------------------
    s = Session(c, 23, 7, "Anything else, sir?",
                "Handle a hotel stay: laundry, repairs, things for the room and a wake-up call.",
                ["Ask whether things can be done in time.", "Use the times of day."],
                ["Verb + 得切 / 得乾淨 / 得好.", "今朝, 琴晚, 聽朝, 後日."])
    s.explain("Say it in Cantonese (FSI section V). You speak to the person sitting next to you.",
              "Say it in Cantonese. You speak to the person sitting next to you, and they reply.")
    s.say("Answer the hotel guest's call.", "先生 有 咩嘢 吩咐 呀 ？", "Yes sir: you called?")
    s.say("Say you have some clothes to be washed: can they be done by tomorrow?", "我 有 啲 衫 要 洗 ， 聽日 洗 唔 洗 " + DAK + " 切 呀 ？",
          "I have some clothes to be washed. Can you get them done by tomorrow?")
    s.say("Say there's a spot: you wonder if it can be got clean.", "呢度 有 個 印 ， 唔知 洗 唔 洗 " + DAK + " 乾淨 呢|ne1 ？",
          "There's a spot here. I wonder whether you can get it clean?")
    s.say("Ask them to press these trousers for you.", "唔該 你 同 我 熨 咗 呢 條 褲 啦 。", "Please get these trousers pressed for me.")
    s.say("Ask for another towel and a bar of soap.", "唔該 你 拎 多 條 毛巾 同 一 舊 番梘 嚟 啦 。",
          "Would you please bring another towel and a bar of soap.")
    s.say("Ask them to wake you at seven tomorrow morning.", "唔該 你 聽朝 七 點 鐘 叫醒 我 啦 。",
          "Please wake me up tomorrow morning at seven.")
    s.say("Say you're leaving the day after tomorrow in the morning.", "我 後日 朝早 走 。", "I'm leaving the day after tomorrow in the morning.")
    s.say("Ask if he arrived the day before yesterday.", "佢 係 唔 係 前日 到 㗎 ？", "Did he arrive the day before yesterday?")
    s.say("Say no, he arrived yesterday morning.", "唔 係 ， 佢 琴日 朝早 到 嘅 。", "No, he arrived yesterday morning.")
    s.character("叫醒")
    out.append(s)
    return out
