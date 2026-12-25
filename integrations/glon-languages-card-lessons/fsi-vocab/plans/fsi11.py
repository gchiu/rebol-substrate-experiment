"""FSI Cantonese Basic Course, Volume 1 (1970), Lesson 11: paying the taxi; changing money (pp. 241-264).

A brother and sister share a taxi to work. She has forgotten her money; he pays,
the driver has no change, and they go to a bank to break a hundred-dollar bill.
The grammar is 添! (taken by surprise), 得 'OK; can do' and 得…咋 'have only',
有得/冇得 + verb 'available to…', amounts (好多, 冇幾多, 好少, 少少), 借住
'lend for a while', 唱散 'break a note' versus 換 'change into', and larger
numbers (百, 千, internal 零).
Source sections: Basic Conversation, Notes 1-8, Drills 1-19, Say It in Cantonese.
Not converted: the dictation parts of Number Drills 17-19 (teacher at a blackboard).
"""
CHAPTER = 11
UNIT = {
    "mainUnitId": "main-1", "number": 11, "title": "FSI 11 — Paying and changing money",
    "level": "foundation", "sourceCourse": "FSI Cantonese Basic Course, Volume 1 (1970)",
    "sourceLessonNumber": 11, "sourcePages": "241-264",
    "description": ("Vocabulary-first conversion of FSI Lesson 11: paying a taxi, getting change, lending money, "
                    "breaking a banknote, saying a lot or a little, and numbers into the thousands. Covers the "
                    "Basic Conversation, Notes, Drills 1-16 and Say It in Cantonese."),
}

WORDS = {
    "好": ("hou2", "good; very", "adjective"),
    "細妹": ("sai3 mui6", "younger sister", "noun"),
    "唔記得": ("m4 gei3 dak1", "forget; forgot", "verb", "FSI mhgeidāk."),
    "帶": ("daai3", "take or bring along; carry", "verb"),
    "添": ("tim1", "particle: oh no! (taken by surprise)", "particle", "FSI tīm!, stressed."),
    "哥哥": ("go1 go1", "elder brother", "noun",
             "FSI uses agō (阿哥 aa3 go1); this course uses 哥哥, which has a recording. Tutor to advise."),
    "唔緊要": ("m4 gan2 jiu3", "never mind; it doesn't matter", "phrase"),
    "找": ("zaau2", "give change", "verb"),
    "找返": ("zaau2 faan1", "give back change", "verb"),
    "得": ("dak1", "OK; all right; can do", "verb"),
    "嘞": ("laak3", "particle: now; that's it (a change)", "particle"),
    "司機": ("si1 gei1", "driver; taxi driver", "noun"),
    "冇得": ("mou5 dak1", "not have (any) available to", "verb"),
    "散銀": ("saan2 ngan2", "small coins; change", "noun", "FSI sáan ngán."),
    "咦": ("ji2", "eh? oh-oh! (surprise, distress)", "interjection", "FSI yí."),
    "唔見": ("m4 gin3", "lose; can't find; be nowhere to be seen", "verb", "FSI mhginjó 'lost'."),
    "嘅|ge2": ("ge2", "particle: is it? (doubt, a rising 'that's how it is')", "particle",
               "FSI gé, sentence suffix ge with rising intonation: 咦, 唔見咗嘅? 'Eh? Lost?'"),
    "喺度": ("hai2 dou6", "here; is here (at this place)", "phrase"),
    "嗱": ("naa4", "here! (handing something over)", "interjection"),
    "用": ("jung6", "use; spend (money)", "verb"),
    "借住": ("ze3 zyu6", "lend (or borrow) for a while", "verb", "FSI jejyuh: 借 + 住 'for a short time'."),
    "幾多": ("gei2 do1", "how much? how many?", "pronoun"),
    "百": ("baak3", "hundred", "number"),
    "紙": ("zi2", "paper; a banknote", "noun"),
    "張": ("zoeng1", "measure word for banknotes and flat things", "classifier"),
    "咋": ("zaa3", "particle: only; just", "particle", "FSI ja (je + a)."),
    "唱散": ("coeng3 saan2", "break (a banknote into smaller ones)", "verb",
             "FSI cheunghòi; 唱散 is the common modern form. Tutor to confirm the term to teach."),
    "唱": ("coeng3", "change (money) into smaller notes or coins", "verb", "FSI cheung."),
    "同": ("tung4", "for (on someone's behalf)", "preposition"),
    "換": ("wun6", "change into larger notes; exchange (currency)", "verb", "FSI wuhn."),
    "未": ("mei6", "not yet", "adverb"),
    "有得": ("jau5 dak1", "have available to; can (be had)", "verb"),
    "賣": ("maai6", "sell", "verb"),
    "好多": ("hou2 do1", "a lot; many; much", "phrase"),
    "但係": ("daan6 hai6", "but", "conjunction"),
    "冇幾多": ("mou5 gei2 do1", "not much; not many", "phrase"),
    "好少": ("hou2 siu2", "very little; very few", "phrase"),
    "少少": ("siu2 siu2", "a little", "phrase"),
    "千": ("cin1", "thousand", "number"),
    "眼鏡": ("ngaan5 geng2", "eyeglasses", "noun", "FSI ngáahngéng."),
    "副": ("fu3", "measure word for eyeglasses", "classifier"),
    "英國": ("jing1 gwok3", "England; Britain", "name"),
}

WORDS_FIRST = ("New words first: listen, repeat, then say each word from its meaning.",
               "First the new words. Listen and repeat, then say each word from its meaning.")
ROLE = ("Role-play. Say each turn aloud in Cantonese, then reveal the answer to check.",)


def sessions(c, Session):
    out = []

    # ---- Session 1: I forgot my money! (BC 1-7; Notes 2, 5) ----------------------------------------
    s = Session(c, 11, 1, "I forgot my money!",
                "Say you forgot something, reassure someone, and tell the driver how much change to give.",
                ["Say 'oh no, I forgot to bring my money!'", "Say 'give me back thirty cents, that'll do'."],
                ["添! at the end: taken by surprise.", "得嘞 'that'll be all right'."])
    s.explain("FSI Lesson 11. A brother and sister share a taxi to work.",
              "Lesson eleven. A brother and sister share a taxi to work.")
    s.explain(*WORDS_FIRST)
    s.word("細妹", "It means younger sister.")
    s.word("唔記得", "It means forget, or forgot.")
    s.word("帶", "It means take, or bring along.")
    s.word("添", "At the end of a sentence it means: oh no! I am surprised.")
    s.build("我 唔記得 帶 錢 添 ！", "Oh no! I forgot to bring my money!")
    s.word("哥哥", "It means elder brother.")
    s.word("唔緊要", "It means never mind, it doesn't matter.")
    s.build("唔緊要 ， 我 有 。", "Never mind, I have some.")
    s.word("找", "It means give change.")
    s.word("找返", "It means give back change.")
    s.word("得", "It means OK, all right, or can do.")
    s.review("嘞")
    s.build("找返 三 毫子 得 嘞 。", "Give me thirty cents change; that'll be fine.")
    s.explain("添! (tim1, stressed) means the speaker has just realised something unexpected: 唔記得帶錢添! "
              "'oh no, I forgot my money!' 得嘞 'that will do; it's all right now'.",
              "This particle, stressed, means you have just realised something: oh no, I forgot my money!",
              "OK plus the particle for a change: that will do.")
    s.listen("我 唔記得 帶 錢 添 ！", "Oh no! I forgot to bring my money!")
    s.explain(*ROLE)
    s.say("You are the sister. Say: oh no, I forgot to bring my money!", "我 唔記得 帶 錢 添 ！",
          "Oh no! I forgot to bring my money!")
    s.say("You are the brother. Say never mind, you have some.", "唔緊要 ， 我 有 。", "Never mind, I have some.")
    s.say("He hands the driver three dollars. Ask for thirty cents back.", "找返 三 毫子 得 嘞 。",
          "Give me thirty cents change; that'll be fine.")
    s.character("帶")
    s.character("找")
    out.append(s)

    # ---- Session 2: do you have small coins? (BC 8-14; Notes 4, 8) ------------------------------------
    s = Session(c, 11, 2, "Do you have small coins?",
                "Say you have no change, ask for small coins, and react when something seems lost.",
                ["Say 'I don't have any change'.", "Say 'Eh? They've gone? Oh, they're here. Here!'"],
                ["冇得 + verb: not have any available to: 冇得找 'no change to give'.", "唔見咗 'lost; gone'."])
    s.explain("The driver has no change.", "The driver has no change.")
    s.explain(*WORDS_FIRST)
    s.word("司機", "It means a driver, or a taxi driver.")
    s.word("冇得", "Before a verb it means: there is none available to.")
    s.build("我 冇得 找 。", "I don't have any change.")
    s.word("散銀", "It means small coins, or change.")
    s.build("你 有 冇 散銀 呀 ？", "Do you have any small coins?")
    s.build("有 ， 有 。", "Yes, I have.")
    s.word("咦", "It is a cry of surprise, like: what? Oh no!")
    s.word("唔見", "It means lose, or can't find.")
    s.word("嘅|ge2", "At the end, rising, it doubts: is it really so?")
    s.build("咦 ！ 唔見 咗 嘅|ge2 ？", "Eh? Disappeared?")
    s.word("喺度", "It means: it is here.")
    s.word("嗱", "It means: here! as you hand something over.")
    s.build("呀 ， 喺度 。 嗱 ， 呢度 七 毫子 。", "Oh, they're here. Here, here's seventy cents.")
    s.explain("冇得 + verb: nothing available to do it with: 冇得找 'no change to give'. 唔見咗 'gone; lost'. "
              "嘅? (ge2) at the end adds doubt: 'is that how it is?'",
              "Not have, plus a verb: nothing available. No change to give.",
              "Lost, with the suffix for a finished action: it has gone.")
    s.listen("你 有 冇 散銀 呀 ？", "Do you have any small coins?")
    s.explain(*ROLE)
    s.say("You are the driver. Say you have no change, and ask if he has small coins.",
          "我 冇得 找 。 你 有 冇 散銀 呀 ？", "I don't have any change. Do you have any small coins?")
    s.say("As the brother, say yes, then, surprised, ask if it has disappeared.", "有 ， 有 。 咦 ！ 唔見 咗 嘅|ge2 ？",
          "Yes, I have. Eh? Disappeared?")
    s.say("Say: oh, they're here. Here, here's seventy cents.", "呀 ， 喺度 。 嗱 ， 呢度 七 毫子 。",
          "Oh, they're here. Here, here's seventy cents.")
    s.character("司機")
    out.append(s)

    # ---- Session 3: I'll lend you some (BC 15-20; Note 1) ----------------------------------------------
    s = Session(c, 11, 3, "I'll lend you some",
                "Offer to lend money, ask how much is needed, and say how much is enough.",
                ["Say 'you'll need some money; I'll lend you some'.", "Ask 'how much do you need?'"],
                ["借住 'lend for a while'.", "先 at the end: first (something else follows)."])
    s.explain("They get out of the taxi.", "They get out of the taxi.")
    s.explain(*WORDS_FIRST)
    s.word("用", "It means use, or spend money.")
    s.build("你 要 錢 用 。", "You'll need some money to use.")
    s.word("借住", "It means lend, for a while.")
    s.build("我 呢度 借住 畀 你 先 啦 。", "I'll lend you some of what I have here.")
    s.review("幾多")
    s.build("要 幾多 呀 ？", "How much do you need?")
    s.build("十 蚊 夠 嘞 。", "Ten dollars will be enough.")
    s.explain("先 'first' goes at the end, and implies something else will follow: 借住畀你先 'I'll lend you some "
              "first (so you can get through the day)'. 等一陣先 'wait a moment first'.",
              "First goes at the end, and means something else will follow: I'll lend you some for now.")
    s.build("等 一陣 先 啦 。", "Wait a minute first.")
    s.listen("要 幾多 呀 ？", "How much do you need?")
    s.explain(*ROLE)
    s.say("As the brother, say she will need some money, and you'll lend her some.",
          "你 要 錢 用 。 我 呢度 借住 畀 你 先 啦 。", "You'll need some money. I'll lend you some.")
    s.say("Ask how much she needs.", "要 幾多 呀 ？", "How much do you need?")
    s.say("As the sister, say ten dollars will be enough.", "十 蚊 夠 嘞 。", "Ten dollars will be enough.")
    s.character("用")
    s.character("借住")
    out.append(s)

    # ---- Session 4: a hundred-dollar bill (BC 21-28; Notes 3, 7) ----------------------------------------
    s = Session(c, 11, 4, "A hundred-dollar bill",
                "Say you only have a large note, and ask a bank teller to break it.",
                ["Say 'I only have a hundred-dollar bill'.", "Ask 'would you please break a hundred-dollar bill for me?'"],
                ["得 + amount + 咋: only have.", "同我 + verb: do it for me."])
    s.explain("They stop at a bank to change the hundred-dollar bill.",
              "They stop at a bank to change the hundred dollar bill.")
    s.explain(*WORDS_FIRST)
    s.word("百", "It means a hundred.")
    s.word("紙", "It means paper. Here: a banknote.")
    s.review("張")
    s.word("咋", "At the end it means: only, just.")
    s.build("我 得 張 一 百 蚊 紙 咋 。", "I only have a hundred-dollar bill.")
    s.word("唱散", "It means break a banknote into smaller ones.")
    s.build("等 我 唱散 咗 畀 你 啦 。", "I'll get it changed and give you the money.")
    s.review("同")
    s.build("唔該 你 同 我 唱散 張 一 百 蚊 紙 啦 。", "Would you please break a hundred-dollar bill for me?")
    s.build("得 。 十 張 十 蚊 紙 好 唔 好 呀 ？", "Sure. Are ten tens OK?")
    s.build("好 呀 。", "Fine.")
    s.explain("得 + amount + 咋 'have only', implying it is not enough: 我得張一百蚊紙咋. Compare 我有兩件恤衫 'I have two shirts' "
              "with 我得兩件恤衫咋 'I have only two shirts'. 同我 'for me, on my behalf'.",
              "Only have, an amount, and the particle for just: I only have a hundred dollar bill.",
              "For me, on my behalf: break it for me.")
    s.listen("唔該 你 同 我 唱散 張 一 百 蚊 紙 啦 。", "Would you please break a hundred-dollar bill for me?")
    s.explain(*ROLE)
    s.say("As the brother, say you only have a hundred-dollar bill.", "我 得 張 一 百 蚊 紙 咋 。",
          "I only have a hundred-dollar bill.")
    s.say("At the bank, ask the teller to break it for you.", "唔該 你 同 我 唱散 張 一 百 蚊 紙 啦 。",
          "Would you please break a hundred-dollar bill for me?")
    s.say("You are the teller. Say sure, and ask if ten tens are OK.", "得 。 十 張 十 蚊 紙 好 唔 好 呀 ？",
          "Sure. Are ten tens OK?")
    s.say("Say you have only two shirts.", "我 得 兩 件 恤衫 咋 。", "I have only two shirts.")
    s.character("紙")
    s.character("百")
    out.append(s)

    # ---- Session 5: is it OK? can you buy it here? (Notes 2, 4; Drills 5-8) ----------------------------
    s = Session(c, 11, 5, "Can you buy it here?",
                "Ask if something is all right or ready, and whether something is available.",
                ["Ask 'is that OK?' and 'is it ready yet?'", "Ask 'where can you buy it?' and 'is it for sale in Hong Kong?'"],
                ["得唔得呀? 'is that OK?'; 得未呀? 'ready yet?'", "有得 / 冇得 + verb: available, not available."])
    s.explain("All right, ready, and available.", "All right, ready, and available.")
    s.explain(*WORDS_FIRST)
    s.build("我 想 而家 食飯 ， 得 唔 得 呀 ？", "I'd like to eat now. Is that OK?")
    s.build("唔 得 。 要 等 一陣 先 。", "Not OK. We have to wait a while.")
    s.word("未", "It means not yet.")
    s.build("我 件 長衫 得 未 呀 ？", "Is my dress ready yet?")
    s.build("未 得 。", "Not yet.")
    s.word("有得", "Before a verb it means: available to.")
    s.review("賣")
    s.build("邊度 有得 賣 呀 ？", "Where can you buy it?")
    s.build("嗰 種 車 ， 香港 有 冇得 賣 呀 ？", "That kind of car: is it for sale in Hong Kong?")
    s.build("佢 飲 晒 啲 汽水 。 咁|gam2 ， 我 冇得 飲 添 。", "He drank up all the soft drinks. So I've none to drink, blast it!")
    s.review("英國")
    s.build("英國 有 日本 啤酒 賣 ， 美國 都 有得 賣 。", "England has Japanese beer for sale; America has it too.")
    s.explain("得唔得呀? 'will that be all right?'; 得未呀? 'is it ready yet?'; 未得 'not yet'. "
              "有得 + verb: there is the chance to: 有得賣 'for sale', 冇得飲 'nothing to drink'.",
              "OK, not OK? Will that be all right? Ready yet? Not yet.",
              "Have available, before a verb: for sale. None to drink.")
    s.listen("邊度 有得 賣 呀 ？", "Where can you buy it?")
    s.explain(*ROLE)
    s.say("Say you'd like to study Cantonese, and ask where one can study it.",
          "我 想 學 廣東話 。 邊度 有得 學 呀 ？", "I'd like to study Cantonese. Where can one study it?")
    s.say("Ask whether that kind of watch is for sale in Japan.", "呢 種 錶 ， 日本 有 冇得 賣 呀 ？",
          "This kind of watch: can you buy it in Japan?")
    s.say("Ask if it's ready yet.", "得 未 呀 ？", "Is it ready yet?")
    s.say("Say it's ready now.", "得 嘞 。", "It's ready.")
    s.character("賣")
    out.append(s)

    # ---- Session 6: a lot, a little (Note 6; Drills 11-13) --------------------------------------------
    s = Session(c, 11, 6, "A lot, a little",
                "Say someone has a lot, not much or very little, and that something is lost.",
                ["Say 'I have very little money, but he has a lot'.", "Say 'Eh, my glasses are gone!'"],
                ["好多 'a lot', 冇幾多 'not much', 好少 'very little', 少少 'a little'.", "但係 'but'."])
    s.explain("A lot, not much, and a little.", "A lot, not much, and a little.")
    s.explain(*WORDS_FIRST)
    s.word("好多", "It means a lot, or many.")
    s.review("但係")
    s.word("冇幾多", "It means not much, or not many.")
    s.word("好少", "It means very little, or very few.")
    s.word("少少", "It means a little.")
    s.build("佢 有 好多 錢 ， 但係 我 冇幾多 咋 。", "He has a lot of money, but I don't have much.")
    s.build("我 得 好少 錢 ， 但係 佢 有 好多 。", "I have very little money, but he has a lot.")
    s.build("畀 少少 糖 我 啦 。", "Please give me a little sugar.")
    s.build("少少 好 啦 。", "A little bit is fine.")
    s.build("佢 有 好多 朋友 ， 但係 我 得 好少 咋 。", "He has a lot of friends, but I have just a few.")
    s.explain("好多, 冇幾多 and 好少 go before a noun, or stand alone: 佢都有好多 'he has a lot too'. "
              "少少 'a little' is for things you can't count, like sugar.",
              "A lot, not much and very little go before a noun, or stand alone.",
              "A little is for things you can't count, like sugar.")
    s.word("眼鏡", "It means eyeglasses.")
    s.word("副", "It is the measure word for eyeglasses.")
    s.build("咦 ， 我 副 眼鏡 唔見 咗 嘅|ge2 ？", "Eh? My glasses are gone?")
    s.build("咦 ， 我 把 遮 唔見 咗 嘅|ge2 ？", "Eh? My umbrella is gone?")
    s.listen("佢 有 好多 錢 ， 但係 我 冇幾多 咋 。", "He has a lot of money, but I don't have much.")
    s.explain(*ROLE)
    s.say("Say you don't have much money, but he has a lot.", "我 冇幾多 錢 ， 但係 佢 有 好多 。",
          "I don't have much money, but he has a lot.")
    s.say("Say he drinks very little beer.", "佢 飲 好少 啤酒 。", "He drinks very little beer.")
    s.say("Surprised, say that your pen is gone.", "咦 ， 我 枝 筆 唔見 咗 嘅|ge2 ？", "Eh? My pen is gone?")
    s.character("眼鏡")
    out.append(s)

    # ---- Session 7: hundreds and thousands; Say It in Cantonese (Drills 2, 14-19; Say It) --------------
    s = Session(c, 11, 7, "Changing money",
                "Ask for notes and coins, change money up and down, use numbers in the thousands, and talk about money.",
                ["Ask to change small notes into a larger one, or to break a large one.",
                 "Say 'a thousand', 'a hundred and one' and 'four thousand and four'."],
                ["換 + larger note; 唱 + smaller notes or coins.", "零 (ling4) marks a missing place: 一百零一 = 101."])
    s.explain("Changing money, and big numbers.", "Changing money, and big numbers.")
    s.explain(*WORDS_FIRST)
    s.word("換", "It means change into a larger note, or exchange currency.")
    s.word("唱", "It means change into smaller notes or coins.")
    s.build("唔該 你 換 張 一 百 蚊 紙 畀 我 啦 。", "Please change these into a hundred-dollar bill for me.")
    s.build("唔該 你 唱 十 個 一 蚊 畀 我 啦 。", "Please change this into ten one-dollar coins for me.")
    s.explain("換 'change up' when you have small notes and want a large one; it also means exchange currency. "
              "唱 'change down' is followed by what you want; 唱散 'break' is followed by the note you have.",
              "Change up, when you have small notes and want a large one.",
              "Change down, followed by what you want. Break, followed by the note you have.")
    s.word("千", "It means a thousand.")
    s.build("一 千", "1000")
    s.build("二 千", "2000")
    s.build("一 百 零 一", "101")
    s.build("四 千 零 四", "4004")
    s.explain("A zero inside a number is said with 零: 一百零一 '101', 四千零四 '4004'. A final zero needs no 零: "
              "二千一 is 2100.",
              "A zero inside a number is said: one hundred, zero, one. A final zero is not said.")
    s.listen("一 百 零 一", "101")
    s.explain("Say it in Cantonese (FSI section V). You speak to the person sitting next to you.",
              "Say it in Cantonese. You speak to the person sitting next to you, and they respond.")
    s.say("Say you forgot to bring money!", "我 唔記得 帶 錢 添 ！", "I forgot to bring money!")
    s.say("They say they'll lend you some: how much do you need?", "我 借住 畀 你 啦 。 要 幾多 呀 ？",
          "I'll lend you some. How much do you need?")
    s.say("Ask if they have enough money to buy beer.", "你 夠 唔 夠 錢 買 啤酒 呀 ？",
          "Do you have enough money to buy beer?")
    s.say("Say: what the…? I can't find my glasses!", "咦 ， 我 副 眼鏡 唔見 咗 嘅|ge2 ？",
          "What the…? I can't find my glasses!")
    s.say("They say they're here, with them.", "喺 我 呢度 。", "They're here by me.")
    s.say("Ask them to break this ten-dollar bill for you.", "唔該 你 同 我 唱散 呢 張 十 蚊 紙 啦 。",
          "Please break this ten-dollar bill for me.")
    s.say("Ask if Hong Kong has that kind of car for sale.", "香港 有 冇得 賣 嗰 種 車 呀 ？",
          "Does Hong Kong have that kind of car for sale?")
    s.say("Say you have very few sweaters, but your younger sister has a lot.",
          "我 得 好少 冷衫=w:冷衫:laang1-saam1 咋 ， 但係 我 細妹 有 好多 。",
          "I have very few sweaters, but my younger sister has a lot.")
    s.say("Tell the driver to keep the change.", "唔使 找 嘞 ！", "Keep the change!")
    s.character("千")
    out.append(s)
    return out
